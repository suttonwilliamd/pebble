/* Diagnostic fixture only. Pause on exact synthetic leaf after real fstatat. */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <sys/stat.h>
#include <unistd.h>
#include <string.h>
#include <errno.h>
#include <stdatomic.h>
static int (*real_fstatat)(int,const char*,struct stat*,int);
static _Atomic int done;
__attribute__((constructor)) static void init(void){real_fstatat=dlsym(RTLD_NEXT,"fstatat");}
int fstatat(int fd,const char *name,struct stat*s,int flags){
 int r=real_fstatat(fd,name,s,flags),e=errno;
 if(r==0&&!strcmp(name,"f064.py")&&!atomic_exchange(&done,1)){
  char x;const char m[]="STAMP_PAUSE f064.py\n";write(1,m,sizeof(m)-1);
  if(read(0,&x,1)!=1)_exit(99);
 }
 errno=e;return r;
}
