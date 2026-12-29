#define _GNU_SOURCE
#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <stdarg.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
/* Test-only pause after the selected descriptor open. No mutations in shim. */
int openat(int dir,const char *p,int flags,...){
    static int (*real)(int,const char*,int,...);
    static unsigned seen;
    if(!real)real=dlsym(RTLD_NEXT,"openat");
    mode_t mode=0;
    if((flags&O_CREAT)||((flags&O_TMPFILE)==O_TMPFILE)){
        va_list v;va_start(v,flags);mode=va_arg(v,int);va_end(v);
    }
    int ret=real(dir,p,flags,mode),e=errno;
    const char *leaf=getenv("PB_STATUS_TEST_PAUSE_NAME");
    const char *number=getenv("PB_STATUS_TEST_PAUSE_COUNT");
    if(ret>=0&&leaf&&number&&!strcmp(p,leaf)&&++seen==(unsigned)atoi(number)){
        char reply;
        write(2,"STATUS-PAUSED\n",14);
        if(read(0,&reply,1)!=1)_exit(88);
    }
    errno=e;return ret;
}
