#define _GNU_SOURCE
#include <dlfcn.h>
#include <fcntl.h>
#include <stdlib.h>
#include <string.h>
#include <stdarg.h>
#include <unistd.h>
#include <errno.h>
/* Test-only observed boundary: the second .pebble directory open follows
   complete initial graph proof and precedes the fresh end physical scan. */
int openat(int fd,const char *p,int flags,...){
 static int (*real_openat)(int,const char*,int,...);
 static unsigned count;
 if(!real_openat)real_openat=dlsym(RTLD_NEXT,"openat");
 mode_t mode=0;
 if((flags&O_CREAT)||((flags&O_TMPFILE)==O_TMPFILE)){
  va_list ap;va_start(ap,flags);mode=va_arg(ap,int);va_end(ap);
 }
 int ret=real_openat(fd,p,flags,mode),e=errno;
 if(ret>=0&&getenv("FSCK_TEST_PAUSE")&&(flags&O_DIRECTORY)&&!strcmp(p,".pebble")&&++count==2){
  char c;
  write(2,"FSCK-END-ANCHOR\n",16);
  if(read(0,&c,1)!=1)_exit(88);
 }
 errno=e;return ret;
}
