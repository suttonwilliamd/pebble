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
static int(*real_open)(const char*,int,...),(*real_openat)(int,const char*,int,...),(*real_close)(int),(*real_fsync)(int),(*real_fdatasync)(int),(*real_renameat2)(int,const char*,int,const char*,unsigned);
static ssize_t(*real_write)(int,const void*,size_t),(*real_pwrite)(int,const void*,size_t,off_t);
static ssize_t(*real_read)(int,void*,size_t),(*real_pread)(int,void*,size_t,off_t);
struct ctr{unsigned long long opens,reads,preads,bytes,writes,pwrites,write_bytes,fsyncs,fdatasyncs,closes,renames;};
static struct ctr total, pack[300];static char names[300][85];static unsigned slots;
static unsigned fds[16384];static int invalid;
/* Record exact successful physical pack pread ranges (not merely read counts).
 * Bounded open-addressed map; fail closed if full. Pack basenames contain
 * content IDs. No bytes, paths or user data retained. Diagnostic single-thread
 * native helper only; this map is NOT a proposed production cache. */
#define RANGE_CAP (1u<<20)
struct range { uint64_t off, len, count; unsigned slot; };
static struct range ranges[RANGE_CAP];
static size_t used;
static int range_invalid;
static uint64_t mix64(uint64_t x) { x ^= x>>30; x *= UINT64_C(0xbf58476d1ce4e5b9); x ^= x>>27; x *= UINT64_C(0x94d049bb133111eb); return x^(x>>31); }
static void record_range(int fd, off_t off, ssize_t n) {
    unsigned s=fd>=0&&fd<16384?fds[fd]:0;
    if(!s||n<=0||off<0||strlen(names[s])!=74||strcmp(names[s]+69,".pack")) return;
    uint64_t a=(uint64_t)off,b=(uint64_t)n;
    size_t i=(size_t)(mix64(a)^mix64(b)^mix64(s))&(RANGE_CAP-1);
    for(size_t probe=0;probe<RANGE_CAP;probe++,i=(i+1)&(RANGE_CAP-1)) {
        struct range *r=&ranges[i];
        if(!r->slot){if(used>=RANGE_CAP*3/4){range_invalid=1;return;}r->slot=s;r->off=a;r->len=b;r->count=1;used++;return;}
        if(r->slot==s&&r->off==a&&r->len==b){r->count++;return;}
    }
    range_invalid=1;
}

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
static int takes_mode(int flags){return (flags&O_CREAT)||((flags&O_TMPFILE)==O_TMPFILE);}
int open(const char*n,int flags,...){mode_t mode=0;if(takes_mode(flags)){va_list a;va_start(a,flags);mode=va_arg(a,int);va_end(a);}int r=real_open?real_open(n,flags,mode):syscall(SYS_openat,AT_FDCWD,n,flags,mode);int e=errno;opened(r,n,flags);errno=e;return r;}
int openat(int d,const char*n,int flags,...){mode_t mode=0;if(takes_mode(flags)){va_list a;va_start(a,flags);mode=va_arg(a,int);va_end(a);}int r=real_openat?real_openat(d,n,flags,mode):syscall(SYS_openat,d,n,flags,mode);int e=errno;opened(r,n,flags);errno=e;return r;}
int close(int fd){int r=real_close?real_close(fd):syscall(SYS_close,fd);int e=errno;if(!r){total.closes++;struct ctr*c=bucket(fd);if(c)c->closes++;if(fd>=0&&fd<16384)fds[fd]=0;}errno=e;return r;}
ssize_t read(int fd,void*b,size_t n){ssize_t r=real_read?real_read(fd,b,n):syscall(SYS_read,fd,b,n);int e=errno;if(r>=0){total.reads++;total.bytes+=r;struct ctr*c=bucket(fd);if(c){c->reads++;c->bytes+=r;}}errno=e;return r;}
ssize_t pread(int fd,void*b,size_t n,off_t off){ssize_t r=real_pread?real_pread(fd,b,n,off):syscall(SYS_pread64,fd,b,n,off);int e=errno;if(r>=0){total.preads++;total.bytes+=r;struct ctr*c=bucket(fd);if(c){c->preads++;c->bytes+=r;}record_range(fd,off,r);}errno=e;return r;}
ssize_t write(int fd,const void*b,size_t n){ssize_t r=real_write?real_write(fd,b,n):syscall(SYS_write,fd,b,n);int e=errno;if(r>=0){total.writes++;total.write_bytes+=r;struct ctr*c=bucket(fd);if(c){c->writes++;c->write_bytes+=r;}}errno=e;return r;}
ssize_t pwrite(int fd,const void*b,size_t n,off_t off){ssize_t r=real_pwrite?real_pwrite(fd,b,n,off):syscall(SYS_pwrite64,fd,b,n,off);int e=errno;if(r>=0){total.pwrites++;total.write_bytes+=r;struct ctr*c=bucket(fd);if(c){c->pwrites++;c->write_bytes+=r;}}errno=e;return r;}
int fsync(int fd){int r=real_fsync?real_fsync(fd):syscall(SYS_fsync,fd);int e=errno;if(!r){total.fsyncs++;struct ctr*c=bucket(fd);if(c)c->fsyncs++;}errno=e;return r;}
int fdatasync(int fd){int r=real_fdatasync?real_fdatasync(fd):syscall(SYS_fdatasync,fd);int e=errno;if(!r){total.fdatasyncs++;struct ctr*c=bucket(fd);if(c)c->fdatasyncs++;}errno=e;return r;}
int renameat2(int a,const char*b,int c,const char*d,unsigned f){int r=real_renameat2?real_renameat2(a,b,c,d,f):syscall(SYS_renameat2,a,b,c,d,f);int e=errno;if(!r)total.renames++;errno=e;return r;}
__attribute__((constructor)) static void init(void){real_open=dlsym(RTLD_NEXT,"open");real_openat=dlsym(RTLD_NEXT,"openat");real_close=dlsym(RTLD_NEXT,"close");real_write=dlsym(RTLD_NEXT,"write");real_pwrite=dlsym(RTLD_NEXT,"pwrite");real_read=dlsym(RTLD_NEXT,"read");real_pread=dlsym(RTLD_NEXT,"pread");real_fsync=dlsym(RTLD_NEXT,"fsync");real_fdatasync=dlsym(RTLD_NEXT,"fdatasync");real_renameat2=dlsym(RTLD_NEXT,"renameat2");if(!real_write||!real_pwrite||!real_open||!real_openat||!real_close||!real_read||!real_pread||!real_fsync||!real_fdatasync||!real_renameat2)invalid=1;}
static void line(const char*n,struct ctr*c,const char*exe){
 char b[768];int z=snprintf(b,sizeof b,"ATR_IO {\"exe\":\"%s\",\"pid\":%ld,\"name\":\"%s\",\"opens\":%llu,\"read\":%llu,\"pread\":%llu,\"read_bytes\":%llu,\"write\":%llu,\"pwrite\":%llu,\"write_bytes\":%llu,\"fsync\":%llu,\"fdatasync\":%llu,\"close\":%llu,\"renameat2\":%llu}\n",exe,(long)getpid(),n,c->opens,c->reads,c->preads,c->bytes,c->writes,c->pwrites,c->write_bytes,c->fsyncs,c->fdatasyncs,c->closes,c->renames);if(z>0&&(size_t)z<sizeof b)(void)syscall(SYS_write,STDERR_FILENO,b,z);else invalid=1;
}
__attribute__((destructor)) static void finish(void){
 char path[1024];ssize_t n=readlink("/proc/self/exe",path,sizeof(path)-1);const char *exe="unknown";
 if(n>0&&n<(ssize_t)sizeof(path)){path[n]=0;exe=path;for(char*q=path;*q;q++)if(*q=='/')exe=q+1;}
 for(const char*q=exe;*q;q++)if(!((*q>='a'&&*q<='z')||(*q>='A'&&*q<='Z')||(*q>='0'&&*q<='9')||*q=='-'||*q=='_'||*q=='.')){invalid=1;exe="unknown";break;}
 for(unsigned i=1;i<=slots;i++)line(names[i],&pack[i],exe);line("TOTAL",&total,exe);
 for(size_t i=0;i<RANGE_CAP;i++)if(ranges[i].slot){
   char b[256];struct range*r=&ranges[i];
   int z=snprintf(b,sizeof b,"PBRANGE %s %ld %s %llu %llu %llu\n",exe,(long)getpid(),names[r->slot],(unsigned long long)r->off,(unsigned long long)r->len,(unsigned long long)r->count);
   if(z>0&&(size_t)z<sizeof b)(void)syscall(SYS_write,STDERR_FILENO,b,z);else range_invalid=1;
 }
 if(range_invalid)(void)syscall(SYS_write,STDERR_FILENO,"PBRANGE_INVALID\n",16);if(invalid)(void)syscall(SYS_write,STDERR_FILENO,"ATR_IO_INVALID\n",15);
}
