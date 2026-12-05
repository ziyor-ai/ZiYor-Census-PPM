#include <cstdint>
#include <cstdio>
#include <string>
// The comment module includes the unrelated redirect transform but only uses
// its own ImBlock predicate. Exclude its whole-file text/dictionary adapter.
#define REDIRECT_TABLE_H_
#define ENC_ONLY_H
#define ENC_ONLY __attribute__((noinline))
#define DIR_INLINE inline __attribute__((always_inline))
#include "neif2/src/readalike_prepr/komm_transform.h"

static const char hex[]="0123456789abcdef";
static std::string scratch, result, tag;
static unsigned long indexed, literal, escaped;
static long mark_position(const char* p,long n) {
    long start,end,after;
    return cmt_find_text(p,n,&start,&end,&after) ? cmt_line_after(p,n,after) : -1;
}

template<bool encode>
static int page(const char* p,long n,long* out_len,const char** out) {
    long m; int changed;
    tag.clear();
    if (encode) {
        const int has_mark=cmt_encode_page(p,n,&m);
        if (has_mark<0) return -1;
        if (has_mark) {p=cmt_ob;n=m;}
        changed=comment_form::KodiereSeite(p,n,&m);
        if (changed<0) return -1;
        if (changed) {p=comment_form::ob;n=m;}
        if (has_mark) {
            long k=mark_position(p,n);
            if (k<0 || k+2>=n || p[k]!=CMT_MARK) return -1;
            long e=k+1;while(e<n && p[e]!='\n') ++e;
            if (e==n) return -1;
            if (p[k+1]==CMT_ESC) {
                tag="~x";++literal;
                for(long j=k+2;j<e;++j) {
                    unsigned c=(unsigned char)p[j];tag+=hex[c>>4];tag+=hex[c&15];
                }
            } else {tag="~i"; ++indexed;tag.append(p+k+1,e-k-1);}
            tag+=',';
            scratch.assign(p,k);scratch.append(p+e+1,n-e-1);p=scratch.data();n=scratch.size();
        }
        long s,e,b,z;
        if (!cmt_find_comment(p,n,&s,&e,&b,&z)) return 0;
        if (z>b && p[b]==comment_form::kEsc) {
            ++escaped;tag+="~e";++b;
        } else if(z>b && p[b]=='~') tag+='~';
        else if(!changed && !has_mark) return 0;
        // cmt_find_comment returns the first byte of the body; b may have
        // advanced over the binary escape of a literal numeric author comment.
        long bs; if (!cmt_find_comment(p,n,&s,&e,&bs,&z)) return -1;
        result.assign(p,bs);result+=tag;result.append(p+b,n-b);
    } else {
        long s,e,b,z;
        if (cmt_find_comment(p,n,&s,&e,&b,&z)) {
            long at=b;
            if (at+1<z && p[at]=='~' && (p[at+1]=='i' || p[at+1]=='x')) {
                bool is_hex=p[at+1]=='x';at+=2;
                tag+=char(CMT_MARK);
                if (is_hex) {tag+=char(CMT_ESC);++literal;} else ++indexed;
                while(at<z && p[at]!=',') {
                    if (!is_hex) {if (p[at]<'0'||p[at]>'9')return -1;tag+=p[at++];}
                    else {
                        if (at+1>=z)return -1;
                        const char* a=strchr(hex,p[at++]);const char* h=strchr(hex,p[at++]);
                        if(!a||!h)return -1;
                        tag+=char(16*(a-hex)+(h-hex));
                    }
                }
                if (at>=z || p[at++]!=',') return -1;
                tag+='\n';
            }
            scratch.assign(p,b);
            if(at+1<z && p[at]=='~') {
                if (p[at+1]=='~') ++at;
                else if (p[at+1]=='e') {scratch+=comment_form::kEsc;at+=2;++escaped;}
                else return -1;
            }
            scratch.append(p+at,n-at);
            if(!tag.empty()) {
                long k=mark_position(scratch.data(),scratch.size());if(k<0)return -1;
                scratch.insert(k,tag);
            }
            p=scratch.data();n=scratch.size();
        }
        changed=comment_form::DekodiereSeite(p,n,&m);
        if(changed<0)return -1;
        if(changed) {p=comment_form::ob;n=m;}
        changed=cmt_decode_page(p,n,&m);
        if(changed<0)return -1;
        if(changed) {p=cmt_ob;n=m;}
        result.assign(p,n);
    }
    *out_len=result.size();*out=result.data();return 1;
}

int main(int argc,char** argv) {
    if(argc!=4)return 2;
    bool ok=page_file(argv[2],argv[3],!strcmp(argv[1],"e")?page<true>:page<false>,0);
    fprintf(stderr,"indexed=%lu literal=%lu escapes=%lu author_hits=%ld new=%ld\n",
            indexed,literal,escaped,comment_form::hits,comment_form::neu);
    return ok?0:3;
}
