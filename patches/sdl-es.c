#define _GNU_SOURCE
#include <stdio.h>
#include <dlfcn.h>
#include <stdlib.h>
#include <string.h>
static void sample(void);
static int probe(void) {
    return getenv("L420_ES_PROBE") != NULL;
}
/* SDL2 per-process EGL/OpenGL subset bridge. Only for the tested ABI. */
#define LOAD(name) __typeof__(&name) next = (__typeof__(&name))dlsym(RTLD_NEXT,#name)
#define EGL_NONE 0x3038
#define EGL_RENDERABLE_TYPE 0x3040
#define EGL_OPENGL_BIT 8
#define EGL_OPENGL_ES3_BIT 0x40
#define EGL_OPENGL_ES_API 0x30A0
#define EGL_OPENGL_API 0x30A2
#define EGL_CONTEXT_CLIENT_VERSION 0x3098
extern const unsigned char *glGetString(unsigned);
extern unsigned glGetError(void);
unsigned eglBindAPI(unsigned api) {
    LOAD(eglBindAPI);
    return next(api == EGL_OPENGL_API ? EGL_OPENGL_ES_API : api);
}
unsigned eglChooseConfig(void *d, const int *a, void **c, int n, int *m) {
    LOAD(eglChooseConfig);
    int attrs[129],i=0;
    for(;a && i<128 && a[i]!=EGL_NONE;i+=2) {
        attrs[i]=a[i];attrs[i+1]=a[i+1];
        if(a[i]==EGL_RENDERABLE_TYPE && (a[i+1]&EGL_OPENGL_BIT)) attrs[i+1]=EGL_OPENGL_ES3_BIT;
    }
    if(i>=128) return 0;
    attrs[i]=EGL_NONE;
    return next(d,attrs,c,n,m);
}
void *eglCreateContext(void *d,void *c,void *s,const int *a) {
    LOAD(eglCreateContext);
    const int es3[]={EGL_CONTEXT_CLIENT_VERSION,3,EGL_NONE};
    (void)a;
    if (!eglBindAPI(EGL_OPENGL_ES_API)) return NULL;
    return next(d,c,s,es3);
}
unsigned eglMakeCurrent(void *d,void *r,void *w,void *c) {
    LOAD(eglMakeCurrent);
    unsigned ok=next(d,r,w,c);
    if(c && ok) fprintf(stderr,"[L420] renderer=%s version=%s\n",glGetString(0x1F01),glGetString(0x1F02));
    return ok;
}
void glShaderSource(unsigned id,int count,const char *const *str,const int *length) {
    LOAD(glShaderSource);
    if(count==1 && str && str[0]) {
        const char *p=str[0];
        size_t n=(length && *length>=0)? (size_t)*length:strlen(p);
        static const char prologue[]="#version 300 es\nprecision highp float;\nprecision highp int;\n";
        if(n>=13 && !memcmp(p,"#version 130\n",13)) {
            const char *parts[]={prologue,p+13};
            int sizes[]={sizeof(prologue)-1,(int)n-13};
            fprintf(stderr,"[L420] GLSL 130 -> ES 300\n");
            next(id,2,parts,sizes);
            return;
        }
    }
    next(id,count,str,length);
}
unsigned eglSwapBuffers(void *d, void *s) {
    LOAD(eglSwapBuffers);
    static unsigned frames;
    if((frames==5 || frames==24 || frames==59 || frames==119) && probe()) sample();
    unsigned err=probe() ? glGetError() : 0;
    unsigned ok=next(d,s);
    frames++;
    if(probe() && (frames==1 || frames%60==0 || !ok || err))
        fprintf(stderr,"[L420] frame=%u swap=%u gl_error=0x%x\n",frames,ok,err);
    if(frames==1 && ok) fprintf(stderr,"[L420] first swap OK\n");
    return ok;
}
void *eglGetProcAddress(const char *name) {
    LOAD(eglGetProcAddress);
    extern void glTexImage2D(unsigned,int,int,int,int,int,unsigned,unsigned,const void*);
    extern void glTexSubImage2D(unsigned,int,int,int,int,int,unsigned,unsigned,const void*);
    if(!strcmp(name,"glTexImage2D")) return (void*)glTexImage2D;
    if(!strcmp(name,"glTexSubImage2D")) return (void*)glTexSubImage2D;
    if(!strcmp(name,"glShaderSource")) return (void*)glShaderSource;
    return next(name);
}
#define GL_RGBA8 0x8058
#define GL_BGRA 0x80E1
#define GL_RGBA 0x1908
#define GL_UNSIGNED_BYTE 0x1401
#define GL_TEXTURE_SWIZZLE_R 0x8E42
#define GL_TEXTURE_SWIZZLE_B 0x8E44
#define GL_RED 0x1903
#define GL_BLUE 0x1905
extern void glTexParameteri(unsigned,unsigned,int);
void glTexImage2D(unsigned t, int l, int in, int w, int h, int b, unsigned f, unsigned ty, const void *p){
    LOAD(glTexImage2D);
    /* Keep the upload zero-copy on the CPU. Swap B/R at texture sampling. */
    if (in==GL_RGBA8 && f==GL_BGRA && ty==GL_UNSIGNED_BYTE) {
        f=GL_RGBA;
        glTexParameteri(t, GL_TEXTURE_SWIZZLE_R, GL_BLUE);
        glTexParameteri(t, GL_TEXTURE_SWIZZLE_B, GL_RED);
    }
    next(t,l,in,w,h,b,f,ty,p);
}
void glTexSubImage2D(unsigned t,int l,int x,int y,int w,int h,unsigned f,unsigned ty,const void*p){
    LOAD(glTexSubImage2D);
    if (f==GL_BGRA && ty==GL_UNSIGNED_BYTE) f=GL_RGBA;
    next(t,l,x,y,w,h,f,ty,p);
}
extern void glReadPixels(int,int,int,int,unsigned,unsigned,void*);
extern void glGetIntegerv(unsigned,int*);
static void sample(void) {
    int v[4]={0};
    glGetIntegerv(0xba2,v);
    if(v[2]<=0 || v[3]<=0 || v[2]>8192 || v[3]>8192) return;
    size_t len=(size_t)v[2]*v[3];
    unsigned *pixels=malloc(len*sizeof(*pixels));
    if(!pixels) return;
    glReadPixels(v[0],v[1],v[2],v[3],0x1908,0x1401,pixels);
    unsigned err=glGetError();
    if(err) {
        fprintf(stderr, "[L420] readback failed gl_error=0x%x\n", err);
        free(pixels);
        return;
    }
    size_t diff=0,nonzero=0;
    for(size_t i=0;i<len;i++){
        if((pixels[i]&0xffffff)!=(pixels[0]&0xffffff)) diff++;
        if(pixels[i]&0xffffff) nonzero++;
    }
    fprintf(stderr,"[L420] readback %dx%d rgb_nonzero=%zu different=%zu\n",v[2],v[3],nonzero,diff);
    free(pixels);
}
