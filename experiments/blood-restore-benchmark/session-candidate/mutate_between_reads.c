#define _GNU_SOURCE
#include <dlfcn.h>
#include <fcntl.h>
#include <stdarg.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
#include <errno.h>
#include <sys/syscall.h>
#include <unistd.h>
static int injected;
int openat(int fd,const char *name,int flags,...){
  mode_t mode=0;
  if(flags&O_CREAT){va_list a;va_start(a,flags);mode=va_arg(a,int);va_end(a);}
  int (*real_openat)(int,const char*,int,...)=dlsym(RTLD_NEXT,"openat");
  int result=real_openat(fd,name,flags,mode);int saved=errno;
  const char *path=getenv("PB_TEST_MUTATE_PATH"),*action=getenv("PB_TEST_MUTATE_ACTION"),*witness=getenv("PB_TEST_MUTATE_WITNESS");
  // Initial physical pack scan never opens .obj; the first object loose
  // probe occurs after opening and reading the verified packed manifest.
  // Test harness supplies absolute disposable filenames only.
  if(!injected&&path&&action&&witness&&strlen(name)>4&&!strcmp(name+strlen(name)-4,".obj")){
    injected=1;int ok=0;int q=-1;
    if(!strcmp(action,"flip")){
      q=syscall(SYS_openat,AT_FDCWD,path,O_RDWR|O_NOFOLLOW|O_CLOEXEC,0);
      if(q>=0){unsigned char b;if(pread(q,&b,1,13)==1){b^=0x80;ok=pwrite(q,&b,1,13)==1;}close(q);}
    }else if(!strcmp(action,"create")){
      q=syscall(SYS_openat,AT_FDCWD,path,O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW|O_CLOEXEC,0600);
      if(q>=0){ok=write(q,"new",3)==3;close(q);}
    }
    q=syscall(SYS_openat,AT_FDCWD,witness,O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW|O_CLOEXEC,0600);
    if(q>=0){write(q,ok?"ok":"bad",ok?2:3);close(q);}
  }
  errno=saved;return result;
}
