#define _CRT_SECURE_NO_WARNINGS
#include <windows.h>
#include <dbghelp.h>
#include <cstdio>
#include <cstdlib>
#pragma comment(lib,"dbghelp.lib")
int main(int c,char**v){
  DWORD pid=atoi(v[1]),tid=atoi(v[2]); int n=c>3?atoi(v[3]):5;
  HANDLE p=OpenProcess(PROCESS_QUERY_INFORMATION|PROCESS_VM_READ,0,pid),t=OpenThread(THREAD_SUSPEND_RESUME|THREAD_GET_CONTEXT|THREAD_QUERY_INFORMATION,0,tid);
  if(!p||!t){printf("open failed %lu\n",GetLastError());return 1;}
  SymSetOptions(SYMOPT_UNDNAME|SYMOPT_DEFERRED_LOADS|SYMOPT_LOAD_LINES); SymInitialize(p,0,TRUE);
  for(int k=0;k<n;++k){
    SuspendThread(t); alignas(16) CONTEXT x{}; x.ContextFlags=CONTEXT_FULL; GetThreadContext(t,&x);
    STACKFRAME64 f{}; f.AddrPC.Offset=x.Rip;f.AddrFrame.Offset=x.Rbp;f.AddrStack.Offset=x.Rsp; f.AddrPC.Mode=f.AddrFrame.Mode=f.AddrStack.Mode=AddrModeFlat;
    DWORD64 a[40]; int m=0; while(m<40&&StackWalk64(IMAGE_FILE_MACHINE_AMD64,p,t,&f,&x,0,SymFunctionTableAccess64,SymGetModuleBase64,0)&&f.AddrPC.Offset) a[m++]=f.AddrPC.Offset;
    ResumeThread(t); printf("== sample %d\n",k);
    for(int i=0;i<m;++i){ char b[sizeof(SYMBOL_INFO)+600]{}; auto*s=(SYMBOL_INFO*)b; s->SizeOfStruct=sizeof(SYMBOL_INFO); s->MaxNameLen=590; DWORD64 d=0; IMAGEHLP_MODULE64 mi{}; mi.SizeOfStruct=sizeof mi; SymGetModuleInfo64(p,a[i],&mi);
      IMAGEHLP_LINE64 l{}; l.SizeOfStruct=sizeof l; DWORD ld=0; bool hl=SymGetLineFromAddr64(p,a[i],&ld,&l); bool hs=SymFromAddr(p,a[i],&d,s);
      printf("%2d %s!%.150s+0x%llx %s:%lu\n",i,mi.ModuleName,hs?s->Name:"?",d,hl?l.FileName:"",hl?l.LineNumber:0); }
    Sleep(150);
  }
}
