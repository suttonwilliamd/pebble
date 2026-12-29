/* Synthetic fault injection for owned disposable fixtures only.
 * Rebind a nominated exact leaf at its second O_RDONLY openat, preserving
 * bytes for HEAD, or overwrite one byte of the synthetic race.bin.
 * No production instrumentation/feature; caller checks action occurred. */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <stdarg.h>
#include <stdlib.h>
#include <string.h>
#include <sys/syscall.h>
#include <sys/types.h>
#include <unistd.h>
#include <stdio.h>
static int seen=0;
static int (*real_openat)(int,const char*,int,...);
int openat(int dir,const char *path,int flags,...){
 mode_t mode=0;
 if(flags&O_CREAT){va_list a;va_start(a,flags);mode=(mode_t)va_arg(a,int);va_end(a);}
 if(!real_openat)real_openat=dlsym(RTLD_NEXT,"openat");
 const char *leaf=getenv("PB_SNAPSHOT_TEST_RACE");
 if(leaf&&strcmp(path,leaf)==0&&(flags&O_ACCMODE)==O_RDONLY&&!(flags&O_DIRECTORY)&&++seen==2){
  if(!strcmp(leaf,"race.bin")){
   int fd=syscall(SYS_openat,dir,path,O_WRONLY|O_NOFOLLOW|O_CLOEXEC,0);
   if(fd>=0){unsigned char x=0x42;if(syscall(SYS_pwrite64,fd,&x,1,0)==1){(void)syscall(SYS_write,2,"fixture-race-applied\n",21);}syscall(SYS_close,fd);}
  }else if(!strcmp(leaf,"HEAD")){
   char buf[8192];int a=syscall(SYS_openat,dir,path,O_RDONLY|O_NOFOLLOW|O_CLOEXEC,0);
   if(a>=0){ssize_t n=syscall(SYS_read,a,buf,sizeof(buf));syscall(SYS_close,a);
    if(n>0&&n<(ssize_t)sizeof(buf)){
     const char *tmp=".pb-capture-race-owned";
     int z=syscall(SYS_openat,dir,tmp,O_WRONLY|O_CREAT|O_EXCL|O_CLOEXEC,0600);
     if(z>=0){ssize_t w=syscall(SYS_write,z,buf,n);syscall(SYS_close,z);
      if(w==n&&syscall(SYS_renameat,dir,tmp,dir,path)==0){(void)syscall(SYS_write,2,"fixture-race-applied\n",21);}else syscall(SYS_unlinkat,dir,tmp,0);
     }
    }
   }
  }
 }
 return flags&O_CREAT?real_openat(dir,path,flags,mode):real_openat(dir,path,flags);
}
