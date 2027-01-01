/* Test-only libc interposer for a named disposable pack. Counts reads that
 * actually cover selected byte; optional nth read injects one byte after read. */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <unistd.h>
#include <stdio.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdlib.h>
#include <errno.h>
#include <string.h>
static unsigned count, fired;
static void observe(int fd,void *buf,ssize_t got,off64_t off){
 const char *target=getenv("PEBBLE_TEST_PACK"),*byte=getenv("PEBBLE_TEST_BYTE"),*nth=getenv("PEBBLE_TEST_NTH");
 if(!target||!byte||got<=0||off<0)return;
 off64_t pos=strtoll(byte,NULL,10);if(pos<off||pos-off>=got)return;
 char link[64],path[4096];snprintf(link,sizeof link,"/proc/self/fd/%d",fd);
 ssize_t n=readlink(link,path,sizeof(path)-1);if(n<0)return;path[n]=0;if(strcmp(path,target)!=0)return;
 count++;
 if(!nth||fired||count!=strtoul(nth,NULL,10))return;
 int out=open(target,O_WRONLY|O_NOFOLLOW|O_CLOEXEC);if(out<0)return;
 unsigned char v=((unsigned char*)buf)[pos-off]^1;
 if(pwrite(out,&v,1,pos)==1)fired=1;
 close(out);
}
ssize_t pread(int fd,void *buf,size_t n,off_t off){ssize_t(*real)(int,void*,size_t,off_t)=dlsym(RTLD_NEXT,"pread");ssize_t r=real(fd,buf,n,off);int e=errno;observe(fd,buf,r,off);errno=e;return r;}
ssize_t pread64(int fd,void *buf,size_t n,off64_t off){ssize_t(*real)(int,void*,size_t,off64_t)=dlsym(RTLD_NEXT,"pread64");ssize_t r=real(fd,buf,n,off);int e=errno;observe(fd,buf,r,off);errno=e;return r;}
__attribute__((destructor)) static void finish(void){if(count){char b[128];int n=snprintf(b,sizeof b,"STUDIO_TEST_PACK count=%u fired=%u\n",count,fired);write(2,b,n);}}
