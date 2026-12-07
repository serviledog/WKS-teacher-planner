/* Start the adjacent AppImage without a FUSE dependency. */
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
int main(int argc,char **argv){
 char here[PATH_MAX],file[PATH_MAX]; ssize_t n=readlink("/proc/self/exe",here,sizeof(here)-1);
 if(n<=0||n>=(ssize_t)sizeof(here)-1)return 1;
 here[n]=0;char *slash=strrchr(here,'/');if(!slash)return 1;*slash=0;
 if(snprintf(file,sizeof(file),"%s/WKS-Staff-Planner-x86_64.AppImage",here)>=(int)sizeof(file))return 1;
 char **args=calloc((size_t)argc+2,sizeof(*args));if(!args)return 1;
 args[0]=file;args[1]="--appimage-extract-and-run";for(int i=1;i<argc;i++)args[i+1]=argv[i];
 execv(file,args);
 const char *msg="Keep Open WKS Staff Planner and the AppImage together in the extracted folder. Check that the AppImage is executable under Properties, Permissions.";
 if(!fork()){execlp("kdialog","kdialog","--error",msg,(char*)0);execlp("zenity","zenity","--error","--text",msg,(char*)0);_exit(1);}
 return 1;
}
