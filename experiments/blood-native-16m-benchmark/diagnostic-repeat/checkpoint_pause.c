#define _GNU_SOURCE
#include <dlfcn.h>
#include <fcntl.h>
#include <stdlib.h>
#include <string.h>
#include <stdarg.h>
#include <unistd.h>
#include <errno.h>
/* Test-only exact observed seam, no production source/test hooks. Signal once
   third .pebble dirfd is obtained: raw index acquisition, session start,
   session graph complete / final root re-anchor. Parent mutates disposable
   repo then acknowledges. Preserve libc result and errno. */
int openat(int fd,const char *p,int flags,...){
 static int (*real_openat)(int,const char*,int,...);
 static unsigned meta_count;
 if(!real_openat)real_openat=dlsym(RTLD_NEXT,"openat");
 mode_t mode=0;
 if((flags&O_CREAT)||((flags&O_TMPFILE)==O_TMPFILE)){
  va_list ap;va_start(ap,flags);mode=va_arg(ap,int);va_end(ap);
 }
 int ret=real_openat(fd,p,flags,mode),e=errno;
 if(ret>=0&&getenv("STAGE_TEST_REPEAT_PAUSE")&&(flags&O_DIRECTORY)&&!strcmp(p,".pebble")&&++meta_count==3){
  char c;
  write(2,"SESSION-END-ANCHOR\n",19);
  if(read(0,&c,1)!=1)_exit(88);
 }
 errno=e;return ret;
}
