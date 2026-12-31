/* AAI bağımsız subsdk9 aralık-tabanlı delta kancası (Skyline / main.npdm gerektirmez).
 *
 * `nn::fs::OpenFile` / `GetFileSize` / `ReadFile` / `CloseFile` çağrılarını yakalar:
 * `<mount>:/.../<ad>.bundle` veya `<mount>:/.../<ad>.assets` açıldığında
 * `<mount>:/tr_delta/<ad>.delta` (`AADL` v1) varsa, aralık tablosuna göre değişmeyen
 * parçaları orijinal RomFS dosyasından, değişen parçaları `.delta` dosyasından okuyarak
 * sanal birleştirilmiş dosyayı sunar.
 */

#include <stdint.h>
#include <stddef.h>

typedef struct {
    uint64_t handle;
} FileHandle;

typedef struct {
    uint32_t value;
} ReadOption;

typedef struct {
    uint64_t addr;
    uint64_t size;
    uint32_t type;
    uint32_t attr;
    uint32_t perm;
    uint32_t device_refcount;
    uint32_t ipc_refcount;
    uint32_t padding;
} MemoryInfo;

#define AADL_SRC_DELTA (1ULL << 63)

typedef struct {
    char     magic[4];   /* "AADL" */
    uint32_t version;    /* 1 */
    uint64_t new_size;
    uint32_t num_segs;
    uint32_t reserved;
    uint64_t data_off;
} AadlHeader;

typedef struct {
    uint64_t virt_off;
    uint64_t length;
    uint64_t src_off;    /* bit63=0 -> orijinal dosya, bit63=1 -> .delta dosyası */
} AadlSeg;

#define MAX_SLOTS    64
#define SLOT_SEG_CAP 512

typedef struct {
    int      used;
    int      cached;
    uint64_t orig_handle;
    uint64_t delta_handle;
    uint64_t new_size;
    uint32_t num_segs;
    uint32_t slot_idx;
} DeltaSlot;

/* ELF64 yapıları */
typedef struct {
    int64_t  d_tag;
    uint64_t d_val;
} Elf64_Dyn;

typedef struct {
    uint32_t st_name;
    uint8_t  st_info;
    uint8_t  st_other;
    uint16_t st_shndx;
    uint64_t st_value;
    uint64_t st_size;
} Elf64_Sym;

#define DT_NULL     0
#define DT_HASH     4
#define DT_STRTAB   5
#define DT_SYMTAB   6
#define DT_GNU_HASH 0x6ffffef5

extern uint64_t svc_query_memory(MemoryInfo *info, uint32_t *page_info, uint64_t addr);
extern uint64_t __aadl_self_base(void);

typedef uint32_t (*fn_OpenFile)(FileHandle *, const char *, int);
typedef void     (*fn_CloseFile)(FileHandle);
typedef uint32_t (*fn_GetFileSize)(int64_t *, FileHandle);
typedef uint32_t (*fn_ReadFile4)(FileHandle, int64_t, void *, size_t);
typedef uint32_t (*fn_ReadFile5)(size_t *, FileHandle, int64_t, void *, size_t);
typedef uint32_t (*fn_ReadFile4Opt)(FileHandle, int64_t, void *, size_t, const ReadOption *);
typedef uint32_t (*fn_ReadFile5Opt)(size_t *, FileHandle, int64_t, void *, size_t, const ReadOption *);

static fn_OpenFile     real_OpenFile     = NULL;
static fn_CloseFile    real_CloseFile    = NULL;
static fn_GetFileSize  real_GetFileSize  = NULL;
static fn_ReadFile4    real_ReadFile4    = NULL;
static fn_ReadFile5    real_ReadFile5    = NULL;
static fn_ReadFile4Opt real_ReadFile4Opt = NULL;
static fn_ReadFile5Opt real_ReadFile5Opt = NULL;

static volatile uint32_t g_lock = 0;
static volatile int      g_resolved = 0;

static DeltaSlot g_slots[MAX_SLOTS];
static AadlSeg   g_seg_pool[MAX_SLOTS * SLOT_SEG_CAP];

static inline void spin_lock(void) {
    while (__atomic_test_and_set(&g_lock, __ATOMIC_ACQUIRE)) {
        __asm__ volatile("yield");
    }
}

static inline void spin_unlock(void) {
    __atomic_clear(&g_lock, __ATOMIC_RELEASE);
}

static int str_eq(const char *a, const char *b) {
    while (*a && *b) {
        if (*a != *b) return 0;
        a++; b++;
    }
    return *a == *b;
}

static size_t str_len(const char *s) {
    size_t n = 0;
    while (s[n]) n++;
    return n;
}

static int ends_with_ci(const char *s, size_t len, const char *ext, size_t elen) {
    if (len < elen) return 0;
    const char *p = s + len - elen;
    for (size_t i = 0; i < elen; i++) {
        char a = p[i];
        char b = ext[i];
        if (a >= 'A' && a <= 'Z') a = (char)(a + 32);
        if (a != b) return 0;
    }
    return 1;
}

static uint32_t elf_hash(const char *name) {
    uint32_t h = 0, g;
    while (*name) {
        h = (h << 4) + (uint8_t)(*name++);
        if ((g = h & 0xf0000000u) != 0) h ^= g >> 24;
        h &= ~g;
    }
    return h;
}

static uint32_t gnu_hash(const char *name) {
    uint32_t h = 5381;
    while (*name) {
        h = (h << 5) + h + (uint8_t)(*name++);
    }
    return h;
}

static void *lookup_in_module(uint64_t base, const char *target) {
    uint32_t mod_off = *(const uint32_t *)(base + 4);
    if (mod_off == 0 || mod_off > 0x2000000u || (mod_off & 3u)) return NULL;
    const uint32_t *mod0 = (const uint32_t *)(base + mod_off);
    if (mod0[0] != 0x30444F4Du) return NULL; /* "MOD0" */

    int32_t dyn_rel = (int32_t)mod0[1];
    const Elf64_Dyn *dyn = (const Elf64_Dyn *)((const uint8_t *)mod0 + dyn_rel);

    const Elf64_Sym *symtab = NULL;
    const char      *strtab = NULL;
    const uint32_t  *hashtab = NULL;
    const uint32_t  *gnuhash = NULL;

    for (int i = 0; i < 256 && dyn[i].d_tag != DT_NULL; i++) {
        if (dyn[i].d_tag == DT_SYMTAB) symtab = (const Elf64_Sym *)(base + dyn[i].d_val);
        else if (dyn[i].d_tag == DT_STRTAB) strtab = (const char *)(base + dyn[i].d_val);
        else if (dyn[i].d_tag == DT_HASH) hashtab = (const uint32_t *)(base + dyn[i].d_val);
        else if (dyn[i].d_tag == DT_GNU_HASH) gnuhash = (const uint32_t *)(base + dyn[i].d_val);
    }
    if (!symtab || !strtab) return NULL;

    if (gnuhash) {
        uint32_t nbuckets  = gnuhash[0];
        uint32_t symoffset = gnuhash[1];
        uint32_t bloom_sz  = gnuhash[2];
        if (nbuckets > 0 && nbuckets <= 0x100000u && bloom_sz <= 0x100000u) {
            const uint32_t *buckets = &gnuhash[4 + bloom_sz * 2];
            const uint32_t *chains  = &buckets[nbuckets];
            uint32_t h = gnu_hash(target);
            uint32_t idx = buckets[h % nbuckets];
            if (idx >= symoffset) {
                int guard = 0;
                while (guard++ < 128) {
                    uint32_t ch = chains[idx - symoffset];
                    if ((ch | 1u) == (h | 1u)) {
                        const Elf64_Sym *s = &symtab[idx];
                        if (s->st_shndx != 0 && s->st_value != 0 && str_eq(strtab + s->st_name, target)) {
                            return (void *)(base + s->st_value);
                        }
                    }
                    if (ch & 1u) break;
                    idx++;
                }
            }
        }
    }

    if (hashtab) {
        uint32_t nbuckets = hashtab[0];
        uint32_t nchains  = hashtab[1];
        if (nbuckets > 0 && nbuckets <= 0x100000u && nchains <= 0x100000u) {
            const uint32_t *buckets = &hashtab[2];
            const uint32_t *chains  = &hashtab[2 + nbuckets];
            uint32_t h = elf_hash(target) % nbuckets;
            uint32_t idx = buckets[h];
            int guard = 0;
            while (idx != 0 && idx < nchains && guard++ < 64) {
                const Elf64_Sym *s = &symtab[idx];
                if (s->st_shndx != 0 && s->st_value != 0 && str_eq(strtab + s->st_name, target)) {
                    return (void *)(base + s->st_value);
                }
                idx = chains[idx];
            }
        }
    }
    return NULL;
}

static void resolve_sdk(void) {
    if (__atomic_load_n(&g_resolved, __ATOMIC_ACQUIRE)) return;
    spin_lock();
    if (!g_resolved) {
        uint64_t self_base = __aadl_self_base();
        uint64_t addr = 0;
        MemoryInfo info;
        uint32_t page_info = 0;

        for (int iter = 0; iter < 4096; iter++) {
            if (svc_query_memory(&info, &page_info, addr) != 0) break;
            if (info.type == 3 && info.perm == 5 && info.addr != self_base && info.size >= 0x1000) {
                void *p_open = lookup_in_module(info.addr, "_ZN2nn2fs8OpenFileEPNS0_10FileHandleEPKci");
                if (p_open) {
                    real_OpenFile     = (fn_OpenFile)p_open;
                    real_CloseFile    = (fn_CloseFile)lookup_in_module(info.addr, "_ZN2nn2fs9CloseFileENS0_10FileHandleE");
                    real_GetFileSize  = (fn_GetFileSize)lookup_in_module(info.addr, "_ZN2nn2fs11GetFileSizeEPlNS0_10FileHandleE");
                    real_ReadFile4    = (fn_ReadFile4)lookup_in_module(info.addr, "_ZN2nn2fs8ReadFileENS0_10FileHandleElPvm");
                    real_ReadFile5    = (fn_ReadFile5)lookup_in_module(info.addr, "_ZN2nn2fs8ReadFileEPmNS0_10FileHandleElPvm");
                    real_ReadFile4Opt = (fn_ReadFile4Opt)lookup_in_module(info.addr, "_ZN2nn2fs8ReadFileENS0_10FileHandleElPvmRKNS0_10ReadOptionE");
                    real_ReadFile5Opt = (fn_ReadFile5Opt)lookup_in_module(info.addr, "_ZN2nn2fs8ReadFileEPmNS0_10FileHandleElPvmRKNS0_10ReadOptionE");
                    break;
                }
            }
            uint64_t next = info.addr + info.size;
            if (next <= addr) break;
            addr = next;
        }
        __atomic_store_n(&g_resolved, 1, __ATOMIC_RELEASE);
    }
    spin_unlock();
}

static uint32_t raw_read(uint64_t handle, int64_t offset, void *buf, size_t size, size_t *out_read) {
    FileHandle fh = { handle };
    size_t got = 0;
    uint32_t rc = real_ReadFile5 ? real_ReadFile5(&got, fh, offset, buf, size)
                                 : (real_ReadFile4(fh, offset, buf, size) == 0 ? (got = size, 0u) : 1u);
    if (out_read) *out_read = got;
    return rc;
}

static int build_delta_path(const char *path, char *out, size_t cap) {
    if (!path) return 0;
    size_t len = str_len(path);
    if (len < 9 || len + 20 >= cap) return 0;
    if (!ends_with_ci(path, len, ".bundle", 7) &&
        !ends_with_ci(path, len, ".assets", 7) &&
        !ends_with_ci(path, len, "/bgimage", 8) &&
        !ends_with_ci(path, len, "/lyrics_en", 10) &&
        !ends_with_ci(path, len, "/ui_images", 10)) {
        return 0;
    }
    size_t colon = 0;
    for (size_t i = 0; i + 1 < len; i++) {
        if (path[i] == ':' && path[i + 1] == '/') {
            colon = i + 2;
            break;
        }
    }
    if (colon == 0) return 0;
    const char *rest = path + colon;
    if (rest[0] == 't' && rest[1] == 'r' && rest[2] == '_' && rest[3] == 'd') return 0;

    const char *base = rest;
    for (const char *p = rest; *p; p++) {
        if (*p == '/') base = p + 1;
    }
    size_t pos = 0;
    for (size_t i = 0; i < colon; i++) out[pos++] = path[i];
    const char *dir = "tr_delta/";
    while (*dir) out[pos++] = *dir++;
    while (*base) out[pos++] = *base++;
    const char *suf = ".delta";
    while (*suf) out[pos++] = *suf++;
    out[pos] = '\0';
    return 1;
}

static int find_slot_copy(uint64_t handle, DeltaSlot *out) {
    int found = 0;
    spin_lock();
    for (int i = 0; i < MAX_SLOTS; i++) {
        if (g_slots[i].used && g_slots[i].orig_handle == handle) {
            *out = g_slots[i];
            found = 1;
            break;
        }
    }
    spin_unlock();
    return found;
}

static int read_seg_at(const DeltaSlot *slot, uint32_t idx, AadlSeg *out) {
    if (slot->cached) {
        *out = g_seg_pool[slot->slot_idx * SLOT_SEG_CAP + idx];
        return 1;
    }
    size_t got = 0;
    int64_t off = (int64_t)(sizeof(AadlHeader) + (uint64_t)idx * sizeof(AadlSeg));
    if (raw_read(slot->delta_handle, off, out, sizeof(AadlSeg), &got) != 0 || got != sizeof(AadlSeg)) {
        return 0;
    }
    return 1;
}

static int find_seg(const DeltaSlot *slot, uint64_t virt_off, AadlSeg *out) {
    uint32_t lo = 0;
    uint32_t hi = slot->num_segs;
    while (lo < hi) {
        uint32_t mid = lo + ((hi - lo) >> 1);
        AadlSeg s;
        if (!read_seg_at(slot, mid, &s)) return 0;
        if (virt_off < s.virt_off) {
            hi = mid;
        } else if (virt_off >= s.virt_off + s.length) {
            lo = mid + 1;
        } else {
            *out = s;
            return 1;
        }
    }
    return 0;
}

static uint32_t do_delta_read(const DeltaSlot *slot, int64_t offset, void *buf, size_t size, size_t *out_read) {
    if (offset < 0) return 0x2002;
    uint64_t uoff = (uint64_t)offset;
    if (uoff >= slot->new_size || size == 0) {
        if (out_read) *out_read = 0;
        return 0;
    }
    uint64_t remain_file = slot->new_size - uoff;
    if ((uint64_t)size > remain_file) size = (size_t)remain_file;

    uint8_t *dst = (uint8_t *)buf;
    size_t total = 0;

    while (size > 0) {
        AadlSeg seg;
        if (!find_seg(slot, uoff, &seg)) return 0x2002;
        uint64_t in_seg = uoff - seg.virt_off;
        uint64_t avail  = seg.length - in_seg;
        size_t chunk = ((uint64_t)size < avail) ? size : (size_t)avail;

        int is_delta = (seg.src_off & AADL_SRC_DELTA) != 0;
        uint64_t base_off = seg.src_off & ~AADL_SRC_DELTA;
        uint64_t fh = is_delta ? slot->delta_handle : slot->orig_handle;
        size_t got = 0;
        uint32_t rc = raw_read(fh, (int64_t)(base_off + in_seg), dst, chunk, &got);
        if (rc != 0) return rc;
        total += got;
        dst   += got;
        uoff  += got;
        size  -= got;
        if (got < chunk) break;
    }
    if (out_read) *out_read = total;
    return 0;
}

/* ==================== DIŞA AÇILAN nn::fs KANCALARI ==================== */

__attribute__((visibility("default")))
uint32_t _ZN2nn2fs8OpenFileEPNS0_10FileHandleEPKci(FileHandle *out, const char *path, int mode) {
    resolve_sdk();
    uint32_t rc = real_OpenFile(out, path, mode);
    if (rc != 0 || !out) return rc;

    char dpath[288];
    if (!build_delta_path(path, dpath, sizeof(dpath))) return 0;

    FileHandle dh = { 0 };
    if (real_OpenFile(&dh, dpath, 1) != 0) return 0;

    AadlHeader hdr;
    size_t got = 0;
    if (raw_read(dh.handle, 0, &hdr, sizeof(hdr), &got) != 0 || got != sizeof(hdr) ||
        hdr.magic[0] != 'A' || hdr.magic[1] != 'A' || hdr.magic[2] != 'D' || hdr.magic[3] != 'L' ||
        hdr.version != 1 || hdr.num_segs == 0) {
        real_CloseFile(dh);
        return 0;
    }

    int slot_idx = -1;
    spin_lock();
    for (int i = 0; i < MAX_SLOTS; i++) {
        if (!g_slots[i].used) {
            g_slots[i].used         = 1;
            g_slots[i].cached       = 0;
            g_slots[i].orig_handle  = out->handle;
            g_slots[i].delta_handle = dh.handle;
            g_slots[i].new_size     = hdr.new_size;
            g_slots[i].num_segs     = hdr.num_segs;
            g_slots[i].slot_idx     = (uint32_t)i;
            slot_idx = i;
            break;
        }
    }
    spin_unlock();

    if (slot_idx < 0) {
        real_CloseFile(dh);
        return 0;
    }

    /* Segment sayısı SLOT_SEG_CAP (512) veya altındaysa RAM önbelleğine tek okumada yükle */
    if (hdr.num_segs <= SLOT_SEG_CAP) {
        size_t tbl_bytes = (size_t)hdr.num_segs * sizeof(AadlSeg);
        size_t tgot = 0;
        if (raw_read(dh.handle, (int64_t)sizeof(AadlHeader),
                     &g_seg_pool[slot_idx * SLOT_SEG_CAP], tbl_bytes, &tgot) == 0 &&
            tgot == tbl_bytes) {
            spin_lock();
            if (g_slots[slot_idx].used && g_slots[slot_idx].orig_handle == out->handle) {
                g_slots[slot_idx].cached = 1;
            }
            spin_unlock();
        }
    }
    return 0;
}

__attribute__((visibility("default")))
void _ZN2nn2fs9CloseFileENS0_10FileHandleE(FileHandle h) {
    resolve_sdk();
    uint64_t dh = 0;
    spin_lock();
    for (int i = 0; i < MAX_SLOTS; i++) {
        if (g_slots[i].used && g_slots[i].orig_handle == h.handle) {
            dh = g_slots[i].delta_handle;
            g_slots[i].used = 0;
            g_slots[i].cached = 0;
            break;
        }
    }
    spin_unlock();
    if (dh) {
        FileHandle d = { dh };
        real_CloseFile(d);
    }
    real_CloseFile(h);
}

__attribute__((visibility("default")))
uint32_t _ZN2nn2fs11GetFileSizeEPlNS0_10FileHandleE(int64_t *out_size, FileHandle h) {
    resolve_sdk();
    DeltaSlot slot;
    if (find_slot_copy(h.handle, &slot)) {
        if (out_size) *out_size = (int64_t)slot.new_size;
        return 0;
    }
    return real_GetFileSize(out_size, h);
}

__attribute__((visibility("default")))
uint32_t _ZN2nn2fs8ReadFileENS0_10FileHandleElPvm(FileHandle h, int64_t offset, void *buf, size_t size) {
    resolve_sdk();
    DeltaSlot slot;
    if (find_slot_copy(h.handle, &slot)) {
        return do_delta_read(&slot, offset, buf, size, NULL);
    }
    return real_ReadFile4(h, offset, buf, size);
}

__attribute__((visibility("default")))
uint32_t _ZN2nn2fs8ReadFileEPmNS0_10FileHandleElPvm(size_t *out_read, FileHandle h, int64_t offset, void *buf, size_t size) {
    resolve_sdk();
    DeltaSlot slot;
    if (find_slot_copy(h.handle, &slot)) {
        return do_delta_read(&slot, offset, buf, size, out_read);
    }
    return real_ReadFile5(out_read, h, offset, buf, size);
}

__attribute__((visibility("default")))
uint32_t _ZN2nn2fs8ReadFileENS0_10FileHandleElPvmRKNS0_10ReadOptionE(
    FileHandle h, int64_t offset, void *buf, size_t size, const ReadOption *opt) {
    resolve_sdk();
    DeltaSlot slot;
    if (find_slot_copy(h.handle, &slot)) {
        return do_delta_read(&slot, offset, buf, size, NULL);
    }
    return real_ReadFile4Opt(h, offset, buf, size, opt);
}

__attribute__((visibility("default")))
uint32_t _ZN2nn2fs8ReadFileEPmNS0_10FileHandleElPvmRKNS0_10ReadOptionE(
    size_t *out_read, FileHandle h, int64_t offset, void *buf, size_t size, const ReadOption *opt) {
    resolve_sdk();
    DeltaSlot slot;
    if (find_slot_copy(h.handle, &slot)) {
        return do_delta_read(&slot, offset, buf, size, out_read);
    }
    return real_ReadFile5Opt(out_read, h, offset, buf, size, opt);
}
