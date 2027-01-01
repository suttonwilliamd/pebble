/* Diagnostic-only interposer on this Linux/glibc native binary.
 * Counts successful calls reaching libc imports, not kernel trace coverage.
 * Reads actual returned lengths. Tracks exact primary pack/index basenames.
 * No private paths emitted, no contents retained. */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <unistd.h>
#include <fcntl.h>
#include <stdarg.h>
#include <sys/syscall.h>
#include <string.h>
#include <errno.h>
#include <time.h>
#include <sys/resource.h>
#include <limits.h>
#include <stdlib.h>
static int(*real_open)(const char*,int,...),(*real_openat)(int,const char*,int,...),(*real_close)(int),(*real_fsync)(int),(*real_fdatasync)(int),(*real_renameat2)(int,const char*,int,const char*,unsigned);
static ssize_t(*real_write)(int,const void*,size_t),(*real_pwrite)(int,const void*,size_t,off_t);
static ssize_t(*real_read)(int,void*,size_t),(*real_pread)(int,void*,size_t,off_t);
struct ctr{unsigned long long opens,reads,preads,bytes,writes,pwrites,write_bytes,fsyncs,fdatasyncs,closes,renames;};
static struct ctr total, pack[300];static char names[300][85];static unsigned slots;
static unsigned fds[16384];static int invalid;
static int slot(const char*path,int flags){
 const char *name=path;for(const char*q=path;*q;q++)if(*q=='/')name=q+1;
 if((flags&O_TMPFILE)==O_TMPFILE)name="ANON_TMPFILE";
 size_t n=strlen(name);
 if(!strcmp(name,"scene.bin")||!strcmp(name,"file000.py")||
    !strcmp(name,"stage-pending")||!strcmp(name,"draft-pending")||
    !strcmp(name,"commit-pending")||!strcmp(name,"draft-commit-pending")||
    !strcmp(name,"intent.bin")||!strcmp(name,"commit-intent.bin")||
    !strcmp(name,"ANON_TMPFILE")||!strcmp(name,"root")||
    !strcmp(name,"pack-catalog"))goto recognized;
 if(n!=73&&n!=74)return 0; // pack- + 64 hex + .idx/.pack
 if(memcmp(name,"pack-",5)!=0)return 0;
 for(unsigned i=5;i<69;i++)if(!((name[i]>='0'&&name[i]<='9')||(name[i]>='a'&&name[i]<='f')))return 0;
 if(strcmp(name+69,".idx")&&strcmp(name+69,".pack"))return 0;
 recognized:
 for(unsigned i=1;i<=slots;i++)if(!strcmp(names[i],name))return i;
 if(slots+1>=300){invalid=1;return 0;}++slots;memcpy(names[slots],name,n+1);return slots;
}
static void opened(int fd,const char *name,int flags){if(fd<0)return;total.opens++;if(fd>=16384){invalid=1;return;}fds[fd]=slot(name,flags);if(fds[fd])pack[fds[fd]].opens++;}
static struct ctr *bucket(int fd){return fd>=0&&fd<16384&&fds[fd]?&pack[fds[fd]]:NULL;}

/* Phase diagnostic only. The trace never retains user bytes/paths, emits only
 * fixed source labels and aggregate counters. No profiler time is a product
 * latency claim. Successful libc imports only. Optional allocation lane must
 * be compiled separately with -DPBP_ALLOC and -fno-builtin. */
typedef unsigned long long U;
static U pbp_sync_ns;
static _Thread_local int pbp_internal;
struct pbp_mem {U alloc_calls,alloc_bytes,realloc_calls,realloc_bytes,frees,copy_calls,copy_bytes,move_calls,move_bytes;};
static struct pbp_mem pbp_memory;
#ifdef PBP_ALLOC
/* Bootstrap only on Linux glibc with this sole LD_PRELOAD layer. Once
 * resolved, forward exactly to RTLD_NEXT. No sizes/live-heap estimates. */
extern void *__libc_malloc(size_t), *__libc_calloc(size_t,size_t), *__libc_realloc(void*,size_t);
extern void __libc_free(void*);
static void *(*pbp_real_malloc)(size_t),*(*pbp_real_calloc)(size_t,size_t),*(*pbp_real_realloc)(void*,size_t);
static void (*pbp_real_free)(void*);
static void *(*pbp_real_memcpy)(void*,const void*,size_t),*(*pbp_real_memmove)(void*,const void*,size_t);
static int pbp_mem_ready;
void *malloc(size_t n){void *p=pbp_real_malloc?pbp_real_malloc(n):__libc_malloc(n);int e=errno;if(pbp_mem_ready&&!pbp_internal&&p){pbp_memory.alloc_calls++;pbp_memory.alloc_bytes+=n;}errno=e;return p;}
void *calloc(size_t n,size_t m){void*p=pbp_real_calloc?pbp_real_calloc(n,m):__libc_calloc(n,m);int e=errno;if(pbp_mem_ready&&!pbp_internal&&p){if(n&&m>SIZE_MAX/n)invalid=1;else{pbp_memory.alloc_calls++;pbp_memory.alloc_bytes+=n*m;}}errno=e;return p;}
void *realloc(void *old,size_t n){void*p=pbp_real_realloc?pbp_real_realloc(old,n):__libc_realloc(old,n);int e=errno;if(pbp_mem_ready&&!pbp_internal&&p){pbp_memory.realloc_calls++;pbp_memory.realloc_bytes+=n;}errno=e;return p;}
void free(void *p){if(pbp_mem_ready&&!pbp_internal&&p)pbp_memory.frees++;if(pbp_real_free)pbp_real_free(p);else __libc_free(p);}
static void *pbp_copy_boot(void*d,const void*s,size_t n,int overlap){volatile unsigned char*dd=d;const volatile unsigned char*ss=s;if(overlap&&(uintptr_t)d>(uintptr_t)s&&(uintptr_t)d-(uintptr_t)s<n){for(size_t i=n;i;i--)dd[i-1]=ss[i-1];}else{for(size_t i=0;i<n;i++)dd[i]=ss[i];}return d;}
void *memcpy(void*d,const void*s,size_t n){void*p=pbp_real_memcpy?pbp_real_memcpy(d,s,n):pbp_copy_boot(d,s,n,0);if(pbp_mem_ready&&!pbp_internal){pbp_memory.copy_calls++;pbp_memory.copy_bytes+=n;}return p;}
void *memmove(void*d,const void*s,size_t n){void*p=pbp_real_memmove?pbp_real_memmove(d,s,n):pbp_copy_boot(d,s,n,1);if(pbp_mem_ready&&!pbp_internal){pbp_memory.move_calls++;pbp_memory.move_bytes+=n;}return p;}
static void pbp_alloc_init(void){pbp_internal++;pbp_real_malloc=dlsym(RTLD_NEXT,"malloc");pbp_real_calloc=dlsym(RTLD_NEXT,"calloc");pbp_real_realloc=dlsym(RTLD_NEXT,"realloc");pbp_real_free=dlsym(RTLD_NEXT,"free");pbp_real_memcpy=dlsym(RTLD_NEXT,"memcpy");pbp_real_memmove=dlsym(RTLD_NEXT,"memmove");if(!pbp_real_malloc||!pbp_real_calloc||!pbp_real_realloc||!pbp_real_free||!pbp_real_memcpy||!pbp_real_memmove)invalid=1;else pbp_mem_ready=1;pbp_internal--;}
#else
static void pbp_alloc_init(void){}
#endif
static U pbp_now(void){struct timespec t;if(clock_gettime(CLOCK_MONOTONIC_RAW,&t)){invalid=1;return 0;}return (U)t.tv_sec*1000000000ULL+(U)t.tv_nsec;}
struct pbp_snapshot {U wall,user,system,sync_ns;struct ctr all,physical,index;struct pbp_mem mem;};
struct pbp_phase {U id,parent;char label[80];struct pbp_snapshot start;};
static struct pbp_phase pbp_stack[96];static unsigned pbp_depth;static U pbp_seq,pbp_markers,pbp_marker_bytes,pbp_thread;static unsigned pbp_work_rows,pbp_closed;
/* No concurrent marker attribution. Check thread count at each observed
 * marker with Linux getdents64 directly, outside the counted workload. This
 * does not claim to detect arbitrary short-lived threads between markers. */
static int pbp_single_thread(void){int fd=(int)syscall(SYS_openat,AT_FDCWD,"/proc/self/task",O_RDONLY|O_DIRECTORY|O_CLOEXEC,0);if(fd<0)return 0;char b[4096];int count=0,ok=1;for(;;){long n=syscall(SYS_getdents64,fd,b,sizeof b);if(n<0){ok=0;break;}if(!n)break;long pos=0;while(pos<n){if(n-pos<20){ok=0;break;}unsigned short reclen=0;/* linux_dirent64 d_reclen offset16, d_name offset19 */reclen=(unsigned char)b[pos+16]|((unsigned short)(unsigned char)b[pos+17]<<8);if(reclen<20||reclen>n-pos){ok=0;break;}if(b[pos+19]>='0'&&b[pos+19]<='9')count++;pos+=reclen;}if(!ok)break;}syscall(SYS_close,fd);return ok&&count==1;}
#define PBP_CTR_FIELDS(X) X(opens) X(reads) X(preads) X(bytes) X(writes) X(pwrites) X(write_bytes) X(fsyncs) X(fdatasyncs) X(closes) X(renames)
#define PBP_ADD(f) a->f+=b->f;
static void pbp_ctr_add(struct ctr*a,const struct ctr*b){PBP_CTR_FIELDS(PBP_ADD)}
#undef PBP_ADD
#define PBP_SUB(f) if(a->f<b->f){invalid=1;a->f=0;}else a->f-=b->f;
static void pbp_ctr_sub(struct ctr*a,const struct ctr*b){PBP_CTR_FIELDS(PBP_SUB)}
#undef PBP_SUB
#define PBP_MEM_FIELDS(X) X(alloc_calls) X(alloc_bytes) X(realloc_calls) X(realloc_bytes) X(frees) X(copy_calls) X(copy_bytes) X(move_calls) X(move_bytes)
#define PBP_MSUB(f) if(a->f<b->f){invalid=1;a->f=0;}else a->f-=b->f;
static void pbp_mem_sub(struct pbp_mem*a,const struct pbp_mem*b){PBP_MEM_FIELDS(PBP_MSUB)}
#undef PBP_MSUB
static U pbp_delta(U a,U b){if(a<b){invalid=1;return 0;}return a-b;}
static struct pbp_snapshot pbp_snapshot(void){struct pbp_snapshot s={0};struct rusage ru;pbp_internal++;if(!pbp_single_thread())invalid=1;s.all=total;s.mem=pbp_memory;s.sync_ns=pbp_sync_ns;for(unsigned i=1;i<=slots;i++){size_t n=strlen(names[i]);if(n==74&&!strcmp(names[i]+69,".pack"))pbp_ctr_add(&s.physical,&pack[i]);else if(n==73&&!strcmp(names[i]+69,".idx"))pbp_ctr_add(&s.index,&pack[i]);}if(getrusage(RUSAGE_SELF,&ru))invalid=1;else{s.user=(U)ru.ru_utime.tv_sec*1000000ULL+(U)ru.ru_utime.tv_usec;s.system=(U)ru.ru_stime.tv_sec*1000000ULL+(U)ru.ru_stime.tv_usec;}s.wall=pbp_now();pbp_internal--;return s;}
static int pbp_valid_label(const char*p,size_t n){if(!n||n>=sizeof pbp_stack[0].label)return 0;for(size_t i=0;i<n;i++){char c=p[i];if(!((c>='a'&&c<='z')||(c>='A'&&c<='Z')||(c>='0'&&c<='9')||c=='_'||c=='-'||c=='.'))return 0;}return 1;}
static void pbp_emit(const struct pbp_phase*p,struct pbp_snapshot s){pbp_internal++;s.wall=pbp_delta(s.wall,p->start.wall);s.user=pbp_delta(s.user,p->start.user);s.system=pbp_delta(s.system,p->start.system);s.sync_ns=pbp_delta(s.sync_ns,p->start.sync_ns);pbp_ctr_sub(&s.all,&p->start.all);pbp_ctr_sub(&s.physical,&p->start.physical);pbp_ctr_sub(&s.index,&p->start.index);pbp_mem_sub(&s.mem,&p->start.mem);char line[4096];int z=snprintf(line,sizeof line,
"PBP_PHASE {\"id\":%llu,\"parent\":%llu,\"label\":\"%s\",\"wall_ns\":%llu,\"user_us\":%llu,\"system_us\":%llu,\"sync_ns\":%llu,\"all\":{\"opens\":%llu,\"read\":%llu,\"pread\":%llu,\"read_bytes\":%llu,\"write\":%llu,\"pwrite\":%llu,\"write_bytes\":%llu,\"fsync\":%llu,\"fdatasync\":%llu,\"close\":%llu,\"renameat2\":%llu},\"pack\":{\"opens\":%llu,\"read\":%llu,\"pread\":%llu,\"read_bytes\":%llu,\"fsync\":%llu},\"index\":{\"opens\":%llu,\"read\":%llu,\"pread\":%llu,\"read_bytes\":%llu,\"fsync\":%llu},\"mem\":{\"alloc_calls\":%llu,\"alloc_bytes\":%llu,\"realloc_calls\":%llu,\"realloc_bytes\":%llu,\"frees\":%llu,\"copy_calls\":%llu,\"copy_bytes\":%llu,\"move_calls\":%llu,\"move_bytes\":%llu}}\n",
p->id,p->parent,p->label,s.wall,s.user,s.system,s.sync_ns,s.all.opens,s.all.reads,s.all.preads,s.all.bytes,s.all.writes,s.all.pwrites,s.all.write_bytes,s.all.fsyncs,s.all.fdatasyncs,s.all.closes,s.all.renames,s.physical.opens,s.physical.reads,s.physical.preads,s.physical.bytes,s.physical.fsyncs,s.index.opens,s.index.reads,s.index.preads,s.index.bytes,s.index.fsyncs,s.mem.alloc_calls,s.mem.alloc_bytes,s.mem.realloc_calls,s.mem.realloc_bytes,s.mem.frees,s.mem.copy_calls,s.mem.copy_bytes,s.mem.move_calls,s.mem.move_bytes);if(z<0||(size_t)z>=sizeof line||syscall(SYS_write,2,line,z)!=z)invalid=1;pbp_internal--;}
/* Return true only for our raw explicit markers. Their physical write is
 * forwarded unchanged, but not counted as application I/O. Instrumentation
 * reports via syscall outside wrappers. */
static int pbp_marker(int fd,const void*v,size_t n,ssize_t got){const char*p=v;if(fd!=2||got<4||n<4||memcmp(p,"PBP_",4)!=0)return 0;pbp_markers++;if(got>=0)pbp_marker_bytes+=(U)got;if(got!=(ssize_t)n||n<9||p[n-1]!='\n'){invalid=1;return 1;}for(size_t i=0;i+1<n;i++)if(p[i]=='\n'){invalid=1;return 1;}U tid=(U)syscall(SYS_gettid);if(!pbp_thread)pbp_thread=tid;else if(pbp_thread!=tid)invalid=1;
 const char*lab=NULL;size_t len=0;int begin=0;
 if(n>=11&&!memcmp(p,"PBP_BEGIN ",10)){lab=p+10;len=n-11;begin=1;}
 else if(n>=9&&!memcmp(p,"PBP_END ",8)){lab=p+8;len=n-9;}
 else if(n>=10&&!memcmp(p,"PBP_WORK ",9)){if(!pbp_depth)invalid=1;pbp_work_rows++;return 1;}
 else {invalid=1;return 1;}
 if(!pbp_valid_label(lab,len)){invalid=1;return 1;}
 if(begin){if(pbp_depth>=sizeof pbp_stack/sizeof pbp_stack[0]){invalid=1;return 1;}struct pbp_phase*q=&pbp_stack[pbp_depth];q->id=++pbp_seq;q->parent=pbp_depth?pbp_stack[pbp_depth-1].id:0;for(size_t i=0;i<len;i++)q->label[i]=lab[i];q->label[len]=0;q->start=pbp_snapshot();pbp_depth++;}
 else {if(!pbp_depth){invalid=1;return 1;}struct pbp_phase*q=&pbp_stack[pbp_depth-1];if(strlen(q->label)!=len||memcmp(q->label,lab,len)){invalid=1;return 1;}struct pbp_snapshot end=pbp_snapshot();pbp_emit(q,end);pbp_depth--;pbp_closed++;}return 1;}
static void pbp_done(void){if(pbp_depth||pbp_closed!=pbp_seq||!pbp_seq)invalid=1;char b[256];int z=snprintf(b,sizeof b,"PBP_DONE {\"phases\":%llu,\"closed\":%u,\"work_rows\":%u,\"markers\":%llu,\"marker_bytes\":%llu,\"invalid\":%d}\n",pbp_seq,pbp_closed,pbp_work_rows,pbp_markers,pbp_marker_bytes,invalid);if(z>0&&(size_t)z<sizeof b)(void)syscall(SYS_write,2,b,z);}

static int takes_mode(int flags){return (flags&O_CREAT)||((flags&O_TMPFILE)==O_TMPFILE);}
int open(const char*n,int flags,...){mode_t mode=0;if(takes_mode(flags)){va_list a;va_start(a,flags);mode=va_arg(a,int);va_end(a);}int r=real_open?real_open(n,flags,mode):syscall(SYS_openat,AT_FDCWD,n,flags,mode);int e=errno;opened(r,n,flags);errno=e;return r;}
int openat(int d,const char*n,int flags,...){mode_t mode=0;if(takes_mode(flags)){va_list a;va_start(a,flags);mode=va_arg(a,int);va_end(a);}int r=real_openat?real_openat(d,n,flags,mode):syscall(SYS_openat,d,n,flags,mode);int e=errno;opened(r,n,flags);errno=e;return r;}
int close(int fd){int r=real_close?real_close(fd):syscall(SYS_close,fd);int e=errno;if(!r){total.closes++;struct ctr*c=bucket(fd);if(c)c->closes++;if(fd>=0&&fd<16384)fds[fd]=0;}errno=e;return r;}
ssize_t read(int fd,void*b,size_t n){ssize_t r=real_read?real_read(fd,b,n):syscall(SYS_read,fd,b,n);int e=errno;if(r>=0){total.reads++;total.bytes+=r;struct ctr*c=bucket(fd);if(c){c->reads++;c->bytes+=r;}}errno=e;return r;}
ssize_t pread(int fd,void*b,size_t n,off_t off){ssize_t r=real_pread?real_pread(fd,b,n,off):syscall(SYS_pread64,fd,b,n,off);int e=errno;if(r>=0){total.preads++;total.bytes+=r;struct ctr*c=bucket(fd);if(c){c->preads++;c->bytes+=r;}}errno=e;return r;}
ssize_t write(int fd,const void*b,size_t n){ssize_t r=real_write?real_write(fd,b,n):syscall(SYS_write,fd,b,n);int e=errno;if(!pbp_marker(fd,b,n,r)&&r>=0){total.writes++;total.write_bytes+=r;struct ctr*c=bucket(fd);if(c){c->writes++;c->write_bytes+=r;}}errno=e;return r;}
ssize_t pwrite(int fd,const void*b,size_t n,off_t off){ssize_t r=real_pwrite?real_pwrite(fd,b,n,off):syscall(SYS_pwrite64,fd,b,n,off);int e=errno;if(r>=0){total.pwrites++;total.write_bytes+=r;struct ctr*c=bucket(fd);if(c){c->pwrites++;c->write_bytes+=r;}}errno=e;return r;}
int fsync(int fd){int saved=errno;U t=pbp_now();errno=saved;int r=real_fsync?real_fsync(fd):syscall(SYS_fsync,fd);int e=errno;U done=pbp_now();if(!r){pbp_sync_ns+=pbp_delta(done,t);total.fsyncs++;struct ctr*c=bucket(fd);if(c)c->fsyncs++;}errno=e;return r;}
int fdatasync(int fd){int saved=errno;U t=pbp_now();errno=saved;int r=real_fdatasync?real_fdatasync(fd):syscall(SYS_fdatasync,fd);int e=errno;U done=pbp_now();if(!r){pbp_sync_ns+=pbp_delta(done,t);total.fdatasyncs++;struct ctr*c=bucket(fd);if(c)c->fdatasyncs++;}errno=e;return r;}
int renameat2(int a,const char*b,int c,const char*d,unsigned f){int r=real_renameat2?real_renameat2(a,b,c,d,f):syscall(SYS_renameat2,a,b,c,d,f);int e=errno;if(!r)total.renames++;errno=e;return r;}
__attribute__((constructor)) static void init(void){pbp_alloc_init();real_open=dlsym(RTLD_NEXT,"open");real_openat=dlsym(RTLD_NEXT,"openat");real_close=dlsym(RTLD_NEXT,"close");real_write=dlsym(RTLD_NEXT,"write");real_pwrite=dlsym(RTLD_NEXT,"pwrite");real_read=dlsym(RTLD_NEXT,"read");real_pread=dlsym(RTLD_NEXT,"pread");real_fsync=dlsym(RTLD_NEXT,"fsync");real_fdatasync=dlsym(RTLD_NEXT,"fdatasync");real_renameat2=dlsym(RTLD_NEXT,"renameat2");if(!real_write||!real_pwrite||!real_open||!real_openat||!real_close||!real_read||!real_pread||!real_fsync||!real_fdatasync||!real_renameat2)invalid=1;}
static void line(const char*n,struct ctr*c,const char*exe){
 char b[768];int z=snprintf(b,sizeof b,"ATR_IO {\"exe\":\"%s\",\"pid\":%ld,\"name\":\"%s\",\"opens\":%llu,\"read\":%llu,\"pread\":%llu,\"read_bytes\":%llu,\"write\":%llu,\"pwrite\":%llu,\"write_bytes\":%llu,\"fsync\":%llu,\"fdatasync\":%llu,\"close\":%llu,\"renameat2\":%llu}\n",exe,(long)getpid(),n,c->opens,c->reads,c->preads,c->bytes,c->writes,c->pwrites,c->write_bytes,c->fsyncs,c->fdatasyncs,c->closes,c->renames);if(z>0&&(size_t)z<sizeof b)(void)syscall(SYS_write,STDERR_FILENO,b,z);else invalid=1;
}
__attribute__((destructor)) static void finish(void){
 char path[1024];ssize_t n=readlink("/proc/self/exe",path,sizeof(path)-1);const char *exe="unknown";
 if(n>0&&n<(ssize_t)sizeof(path)){path[n]=0;exe=path;for(char*q=path;*q;q++)if(*q=='/')exe=q+1;}
 for(const char*q=exe;*q;q++)if(!((*q>='a'&&*q<='z')||(*q>='A'&&*q<='Z')||(*q>='0'&&*q<='9')||*q=='-'||*q=='_'||*q=='.')){invalid=1;exe="unknown";break;}
 pbp_done();for(unsigned i=1;i<=slots;i++)line(names[i],&pack[i],exe);line("TOTAL",&total,exe);if(invalid)(void)syscall(SYS_write,STDERR_FILENO,"ATR_IO_INVALID\n",15);
}
