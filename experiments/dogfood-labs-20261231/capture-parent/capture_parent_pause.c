/* Diagnostic fixture only: pause after real first selected leaf openat. */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <fcntl.h>
#include <unistd.h>
#include <string.h>
#include <errno.h>
#include <stdatomic.h>
#include <stdarg.h>
static int(*real_openat)(int,const char*,int,...);
static _Atomic int done;
__attribute__((constructor)) static void init(void){real_openat=dlsym(RTLD_NEXT,"openat");}
int openat(int fd,const char *name,int flags,...){
 mode_t m=0;if((flags&O_CREAT)||((flags&O_TMPFILE)==O_TMPFILE)){va_list a;va_start(a,flags);m=va_arg(a,int);va_end(a);}
 int r=real_openat(fd,name,flags,m),e=errno;
 if(r>=0&&!strcmp(name,"f064.py")&&!atomic_exchange(&done,1)){
  char x;const char msg[]="CAPTURE_PAUSE f064.py\n";write(1,msg,sizeof(msg)-1);
  if(read(0,&x,1)!=1)_exit(99);
 }
 errno=e;return r;
}
