// chercher <monde> <guide> <graine> <secondes> <sortie> : explore la salle au hasard depuis ses meilleures situations, puis garde la solution la plus tolerante
#include "madeline.h"
#include <time.h>
#define CAP (1<<18)
#define PLEIN 150000
typedef struct {Etat s; int parent; short n[4]; short k[4]; int8_t nk,vieux; int vus; float score; int t; uint64_t cle;} Noeud;
static Noeud*N; static int nn; static int*H; static float *champ; static int nch; static struct{float x,y,r;int dashs,pris,sol,froid;float vy;}J[16]; static int nj; static uint64_t gr;
bool rythme(void); static int FINM=-1; static int ng; static float *GX,*GY; static int*GK; static float poidsElan=35,poidsD=1.7f; static int finesse=8,feuactif,phase=12,maxt=1500;
static inline uint64_t R(void){gr^=gr<<13;gr^=gr>>7;gr^=gr<<17;return gr;} static inline int al(int n){return R()%n;} static inline float fr(void){return (R()&0xffffff)/16777216.f;}
static double tps(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec+t.tv_nsec*1e-9;}
static float dist(const Etat*s){ // champ : une valeur par case de 8 px (interpolee avec les voisines)
  float X=(s->x-gx)/8.f,Y=(s->y-5-gy)/8.f,b=3000;int c=(int)X,r=(int)Y; float*C=champ+s->stage*gw*gh;
  for(int j=-1;j<=1;j++)for(int i=-1;i<=1;i++){int a=c+i,d=r+j;if(a<0||d<0||a>=gw||d>=gh)continue;float v=C[d*gw+a];if(v>=3000)continue;if(i&&j&&(grille[r][a]||grille[d][c]))continue;float dx=X-a-.5f,dy=Y-d-.5f;v+=5*sqrtf(dx*dx+dy*dy);if(v<b)b=v;} return b;}
static void jalon(Etat*s,int avant){while(s->stage<nj){int i=s->stage;float dx=fabsf(s->x-J[i].x),dy=fabsf(s->y-5-J[i].y); if(dx<J[i].r&&dy<J[i].r+4&&s->dashes>=J[i].dashs&&(!J[i].pris||s->dashes>avant)&&(!J[i].sol||s->ground)&&s->vy<=J[i].vy&&(J[i].froid<0||J[i].froid==s->cold))s->stage++;else break;}}
static uint64_t cle(const Etat*s,int t){uint64_t h=1469598103934665603ull;
  #define M(v) (h=(h^(uint64_t)(uint32_t)(int)(v))*1099511628211ull,h^=h>>29)
  M(s->stage);M(floorf((float)s->x/finesse));M(floorf((float)s->y/finesse));M(rintf(s->vx/50));M(rintf(s->vy/50));M(s->dashes*8+s->st);M(s->cold);M(s->sta<30);M(s->grace>0);if(s->st==PLUME)M(s->vol0?-1-s->volN/4:s->volT*5);M(s->freeze>0);
  if(s->st==BULLE)M(s->bulT/3); if(s->oE)M(s->oE*64+s->oT/8); if(s->fuite)M(500+s->fuite/4); for(int i=0;i<npo;i++){const Pois*p=&s->po[i];if(p->st==0&&p->ax==ent[ipo[i]].x&&p->ay==ent[ipo[i]].y)continue;M(i*9+p->st);if(p->st==2)M(p->tg/20);else{M(p->x/3);M(p->y/3);}} for(int i=0;i<nme;i++){const Med*m=&s->me[i];if(s->tient==i+1){M(7000+i);M(s->minH>0);continue;}if(m->x==(int)ent[ime[i]].x&&m->y==(int)ent[ime[i]].y)continue;M(i*9+m->mort);if(!m->mort){M(m->x/6);M(m->y/6);}} if(s->st==PRISE)M(s->pkN); if(noi){M(s->oi.seg*16+s->oi.ph);if(s->oi.st==1||s->oi.st==2){M(s->oi.x/6);M(s->oi.y/6);}} if(s->nE>1){M(floorf(s->nx/12)*2+s->nC);M(s->nY/6);} if(s->vent!=0)M(s->vent/300); if(s->ventY!=0)M(s->ventY/150+99); if(feuactif)M(s->temps/phase); if(aCassette())M(phaseCass(s)); if(s->elI|s->elW)M(s->elI*8+(s->elW+9)/10); if(s->rub[0]|s->rub[1]|s->rub[2]|s->rub[3]|s->rub[4]|s->rub[5]|s->rub[6]|s->rub[7]){int z_=0;for(int i=0;i<8;i++)z_=z_*7+(s->rub[i]>60?6:s->rub[i]/12);M(z_);}; int c=0;for(int i=0;i<MR;i++)if(s->rt[i]>0)c=c*31+i+1;M(c);M(s->casse);if(s->porte)M(1+s->porte/40);if(s->bou)M(s->bou*3+1);for(int i=0;i<4;i++)if(s->p[i].st)M(i*8+s->p[i].st+(int)(s->p[i].sp/40)*64);for(int i=0;i<6;i++)if(s->miS[i])M(i*4+s->miS[i]);
  for(int i=0;i<MB;i++){const Bloc*b=&s->b[i];if(b->st||b->speed!=0){M(i*8+b->st);M(b->x/3);M(b->y/3);}} return h?h:1;}
static float note(const Etat*s,int t){return t+poidsD*dist(s)-poidsElan*s->dashes;}
static int ajouter(const Etat*s,int par,const short*n,const short*k,int nk,int t){
  if(dist(s)>=3000||t>maxt)return -1; uint64_t c=cle(s,t);float sc=note(s,t);uint32_t p=c&(CAP-1);
  while(H[p]>=0){Noeud*x=&N[H[p]];if(x->cle==c){if(sc<x->score-2&&H[p]!=par){ // meilleur chemin : on remplace, sauf si c'est un ancetre
        if(nn>=PLEIN)return -1; int vu=x->vus;x->vieux=1;x->vus+=1000000;x=&N[nn];x->s=*s;x->parent=par;x->nk=nk;memcpy(x->n,n,8);memcpy(x->k,k,8);x->vus=vu/2;x->vieux=0;x->score=sc;x->t=t;x->cle=c;H[p]=nn;return nn++;}return -1;}p=(p+1)&(CAP-1);}
  if(nn>=PLEIN)return -1; Noeud*x=&N[nn];x->s=*s;x->parent=par;x->nk=nk;memcpy(x->n,n,8);memcpy(x->k,k,8);x->vus=0;x->vieux=0;x->score=sc;x->t=t;x->cle=c;H[p]=nn;return nn++;}
static const short HUIT[8]={KR,KL,KU,KD,KR|KU,KL|KU,KR|KD,KL|KD};
static int geste0(const Etat*s,short*n,short*k){ // jusqu'a 4 appuis tires au hasard
  int m=0; if(s->st==PLUME&&al(8)){int L=1+al(3);while(m<L){n[m]=2+al(s->vol0?28:18);k[m++]=al(14)?HUIT[al(8)]:0;}if(al(10)==0){n[m]=(short[]){15,9,16}[al(3)];k[m++]=HUIT[al(8)]|KX|PX;}return m;}
  if(ng&&al(6)==0){ // le geste du trace, juste ici
    int b=0;float bd=1e9;for(int i=0;i<ng-2;i++){float dx=GX[i]-s->x,dy=GY[i]-s->y,vx=(GX[i+1]-GX[i])*60-s->vx,vy=(GY[i+1]-GY[i])*60-s->vy;float d=dx*dx+dy*dy+(vx*vx+vy*vy)/200;if(d<bd){bd=d;b=i;}}
    int i=b+1+al(3),f=i+6+al(26);while(i<f&&i<ng&&m<4){int q=GK[i];int j=i+1;while(j<f&&j<ng&&GK[j]==(q&~(PJ|PX|KDM)))j++;n[m]=j-i;k[m++]=q;i=j;}if(m)return m;}
  if(nb_blocs()&&(s->ground||s->st==CLIMB)&&al(3)==0){n[0]=1+al(34);k[0]=s->ground?(al(3)?0:HUIT[al(2)]):(KG|(al(3)?0:KU));short d=(short[]){KR,KL,0,KU}[al(4)];n[1]=8+al(19);k[1]=d|KJ|PJ;return 2;}
  int L=(int[]){1,1,2,2,3}[al(5)];
  while(m<L){float h=fr();short d=(short[]){KR,KL,0}[al(3)];
    if(h<.28f&&(s->dashes||m)){short t=HUIT[al(8)];n[m]=(short[]){15,15,16,12,19}[al(5)];k[m++]=t|KX|PX|(al(6)?0:KDM); if(al(3)==0&&m<4){n[m-1]=5+al(12);n[m]=2+al(19);k[m++]=(t&(KR|KL))|KJ|PJ;}}
    else if(h<.55f){n[m]=1+al(20);k[m++]=d|KJ|PJ;}
    else if(h<.68f){n[m]=3+al(26);k[m++]=KG|(short[]){KU,0,KU|KR,KU|KL,KD}[al(5)];}
    else if(h<.73f){n[m]=4+al(40);k[m++]=0;}
    else {n[m]=1+al(22);k[m++]=d|(al(8)==0?KD:0);}}
  return m;}
static int GARDE=0;      // cette etape se fait meduse en main du debut a la fin
static int geste(const Etat*s,short*n,short*k){int m=geste0(s,n,k); if(s->tient&&(GARDE||al(4)))for(int i=0;i<m;i++)k[i]|=KG; return m;}      // une meduse en main : la plupart du temps on ne la lache pas
static int ASSEZ=60; static int PRE[16000],npre;   // un debut de trajet deja trouve, garde tel quel
static int chemin(int i,const short*n,const short*k,int nk,int*T){int st[16000],p=0;for(int a=i;a>=0;a=N[a].parent)st[p++]=a;int t=0;for(;t<npre;t++)T[t]=PRE[t];while(p--){Noeud*x=&N[st[p]];for(int a=0;a<x->nk;a++)for(int b=0;b<x->n[a];b++)if(t<15990)T[t++]=b?x->k[a]&~(PJ|PX|KDM):x->k[a];}
  for(int a=0;a<nk;a++)for(int b=0;b<n[a];b++)if(t<15990)T[t++]=b?k[a]&~(PJ|PX|KDM):k[a];return t;}
static float BALAI=12.566f;   // de combien les boules rebondissantes peuvent etre en avance ou en retard (tout le cycle si on ne connait pas leur phase)
static int MX,MY; static long faux; static int NVIE; static float DEC=0; static int jouer(const int*T,int n){Etat s;naitre(&s);s.feu+=DEC*s.fmul;for(int i=0;i<n;i++){pas(&s,T[i]);if(s.won)return FINM<0||FINM==s.cold?i+1:-1;if(s.dead){NVIE=i;MX=s.x;MY=s.y;return -1;}}NVIE=n;MX=s.x;MY=s.y;for(int i=0;i<12;i++){pas(&s,T[n-1]&~(PJ|PX));if(s.won)return FINM<0||FINM==s.cold?n+i+1:-1;if(s.dead)return -1;}return 0;}
static float BRUIT=.05f; static int secouer(const int*T,int n,int*V){ // chaque touche part une image trop tot ou trop tard, comme au vrai clavier (les retards ne s'accumulent pas)
  int m=0,fin=0;for(int i=0;i<n;){int j=i+1;while(j<n&&T[j]==(T[i]&~(PJ|PX|KDM)))j++; float a=fr();int f=j+(a<BRUIT?-1:a<2*BRUIT?1:0); if(f<=m)f=m+1; for(int b=0;m<f&&m<15990;b++)V[m++]=b?T[i]&~(PJ|PX|KDM):T[i];i=j;}(void)fin;return m;}
static float note2(const int*T,int n,int e){ // comme solide, mais un essai rate compte pour la part du trajet qu'il a faite
  static int V[16000];float b=0;for(int i=0;i<e;i++){for(int j=0;j<8;j++)phB[j]=(BALAI<12?fr()-.5f:fr())*BALAI;DEC=(al(3)-1)*DT;CDB=al(5)-2;int m=secouer(T,n,V);int r=jouer(V,m);b+=r>0?1:.7f*fmin(1,(float)NVIE/n);}memset(phB,0,sizeof phB);DEC=0;CDB=0;return b/e;}
static void prolonger(int*T,int n,int r){for(int i=n;i<r&&i<15999;i++)T[i]=T[n-1]&~(PJ|PX|KDM);}   // elle garde la derniere touche jusqu'a la sortie
static float solide(const int*T,int n,int e){int V[16000],b=0;for(int i=0;i<e;i++){for(int j=0;j<8;j++)phB[j]=(BALAI<12?fr()-.5f:fr())*BALAI;DEC=(al(3)-1)*DT;CDB=al(5)-2;int m=secouer(T,n,V);if(jouer(V,m)>0)b++;}memset(phB,0,sizeof phB);DEC=0;CDB=0;return (float)b/e;}
static int cmpf(const void*a,const void*b){float x=*(float*)a,y=*(float*)b;return x<y?-1:x>y;}
static void trier(void){ // memoire pleine : garder les meilleures pistes, quelques-unes par endroit, et leurs ancetres
  char*g=calloc(nn,1);float*z=malloc(4*nn);int smax=0;for(int i=0;i<nn;i++)if(N[i].s.stage>smax)smax=N[i].s.stage;
  #define NOTE(i) (N[i].score-400*N[i].s.stage+4*N[i].vus)
  for(int i=0;i<nn;i++)z[i]=NOTE(i);qsort(z,nn,4,cmpf);float seuil=z[nn/6];free(z);
  #define NC 65536
  static float bc[NC][3];static int bi[NC][3];for(int i=0;i<NC;i++)for(int j=0;j<3;j++)bi[i][j]=-1;
  for(int i=0;i<nn;i++){if(N[i].vieux)continue;if(NOTE(i)<=seuil)g[i]=1;const Etat*s=&N[i].s;int m=0;for(int j=0;j<MR;j++)if(s->rt[j]>0)m=m*7+j+1;
    uint32_t h=((s->x-gx)/16*7919u+(s->y-gy)/16*104729u+s->dashes*31u+s->cold*7u+s->stage*1009u+m*13007u)%NC;float q=NOTE(i);
    for(int j=0;j<3;j++)if(bi[h][j]<0||q<bc[h][j]){for(int l=2;l>j;l--){bi[h][l]=bi[h][l-1];bc[h][l]=bc[h][l-1];}bi[h][j]=i;bc[h][j]=q;break;}}
  for(int i=0;i<NC;i++)for(int j=0;j<3;j++)if(bi[i][j]>=0)g[bi[i][j]]=1;
  for(int i=nn-1;i>=0;i--)if(g[i])for(int a=N[i].parent;a>=0&&!g[a];a=N[a].parent)g[a]=1;
  int*nv=malloc(4*nn),m=0;for(int i=0;i<nn;i++)nv[i]=g[i]?m++:-1;
  for(int i=0;i<nn;i++)if(g[i]){if(nv[i]!=i)N[nv[i]]=N[i];}
  nn=m;for(int i=0;i<nn;i++)if(N[i].parent>=0)N[i].parent=nv[N[i].parent];
  memset(H,-1,4*CAP);for(int i=0;i<nn;i++)if(!N[i].vieux){uint32_t p=N[i].cle&(CAP-1);while(H[p]>=0)p=(p+1)&(CAP-1);H[p]=i;} free(nv);free(g);}
static float mesure2(const int*T,int n,int e,uint64_t g){uint64_t t=gr;gr=g;float q=note2(T,n,e);gr=t;return q;}
static float mesure(const int*T,int n,int e,uint64_t g){uint64_t t=gr;gr=g;float q=solide(T,n,e);gr=t;return q;}
static int muter(const int*T,int n,int*V){ // une petite retouche au hasard : des appuis plus longs, plus courts, deplaces, ou supprimes
  static int d[8000],l[8000];int m=0;for(int i=0;i<n;){int j=i+1;while(j<n&&T[j]==(T[i]&~(PJ|PX|KDM)))j++;d[m]=T[i];l[m++]=j-i;i=j;}
  int z=1+al(3);while(z--){int i=al(m),k=al(10),x=1+al(al(3)?3:9);if(k<3)l[i]+=x;else if(k<6)l[i]=l[i]>x?l[i]-x:l[i];else if(k<8&&i+1<m){int y=al(2)?x:-x;if(l[i]+y>0&&l[i+1]-y>0){l[i]+=y;l[i+1]-=y;}}
    else if(k==8&&m>3&&!(d[i]&(PJ|PX))){if(i)l[i-1]+=al(2)?l[i]:0;for(int j=i;j<m-1;j++){d[j]=d[j+1];l[j]=l[j+1];}m--;}
    else if(k==9){static const short u[]={KR,KL,KU,KD,KG};if(!(d[i]&KX)){int w=u[al(5)];d[i]^=w;if(d[i]&w&KR)d[i]&=~KL;if(d[i]&w&KL)d[i]&=~KR;if(d[i]&w&KU)d[i]&=~KD;if(d[i]&w&KD)d[i]&=~KU;}}}
  int o=0;for(int i=0;i<m;i++)for(int b=0;b<l[i]&&o<15990;b++)V[o++]=b?d[i]&~(PJ|PX|KDM):d[i];return o;}
static int fragile(char**v){ // chercher <monde> ou <graine> 0 <solution> : ou echoue-t-elle quand les touches tremblent ?
  static int B[16000],V[16000];int n=0;FILE*F=fopen(v[5],"r");while(n<15990&&fscanf(F,"%d",&B[n])==1)n++;fclose(F);int ok=0,c[400]={0},px[400],py[400],pt[400],nc=0;
  for(int i=0;i<3000;i++){for(int j=0;j<8;j++)phB[j]=(BALAI<12?fr()-.5f:fr())*BALAI;DEC=(al(3)-1)*DT;CDB=al(5)-2;int m=secouer(B,n,V);if(jouer(V,m)>0){ok++;continue;}int k=0;while(k<nc&&(abs(px[k]-MX)>14||abs(py[k]-MY)>14))k++;if(k==nc){if(nc>=400)continue;px[k]=MX;py[k]=MY;pt[k]=NVIE;nc++;}c[k]++;}
  printf("%d reussites sur 3000\n",ok);for(int q=0;q<14;q++){int b=0;for(int k=1;k<nc;k++)if(c[k]>c[b])b=k;if(!c[b])break;printf("  %4d morts vers (%d,%d) image %d\n",c[b],px[b],py[b],pt[b]);c[b]=0;}return 0;}
static int solidifier(char**v,double lim){ // chercher <monde> - <graine> <secondes> <solution> : rend une solution plus tolerante
  static int B[16000],V[16000],A[16000];int n=0;FILE*F=fopen(v[5],"r");while(n<15990&&fscanf(F,"%d",&B[n])==1)n++;fclose(F); int r=jouer(B,n);if(r<=0){printf("la solution ne marche pas\n");return 1;}prolonger(B,n,r);n=r;
  uint64_t g=gr;float q0=mesure(B,n,2000,g+7),q=mesure2(B,n,200,g);double t0=tps();long it=0;int na=n;memcpy(A,B,n*4);float qa=q; // A : la piste en cours ; B : la meilleure
  while(tps()-t0<lim&&q<.985f){it++;double av=(tps()-t0)/lim;int l=muter(A,na,V);int w=jouer(V,l);if(w<=0)continue;prolonger(V,l,w);l=w;float p=mesure2(V,l,40,g+it);if(p<qa-.12f)continue;p=mesure2(V,l,200,g+it%5);
    if(p>=qa-.03f*(1-av)){memcpy(A,V,l*4);na=l;qa=p;if(p>q){float p2=mesure2(V,l,600,g+99);if(p2>q){q=p2;memcpy(B,V,l*4);n=l;}}} else if(qa<q-.08f){memcpy(A,B,n*4);na=n;qa=q;}}
  F=fopen(v[5],"w");for(int i=0;i<n;i++)fprintf(F,"%d ",B[i]);fclose(F);printf("solidite %.2f -> %.2f, %d images, %ld retouches\n",q0,mesure(B,n,2000,g+7),n,it);return 0;}
int main(int c,char**v){if(getenv("BRUIT"))BRUIT=atof(getenv("BRUIT")); /* la part de touches qui partent une image trop tot (ou trop tard) */  charger(v[1]);gr=88172645463325252ull*(2*atoi(v[3])+1);for(int i=0;i<20;i++)R(); double lim=atof(v[4]),t0=tps(); if(!strcmp(v[2],"ou"))return fragile(v); if(!strcmp(v[2],"-")){if(c>6)FINM=atoi(v[6]);return solidifier(v,lim);}
  FILE*F=fopen(v[2],"r");char m[32]; while(fscanf(F,"%31s",m)==1){ if(!strcmp(m,"champs")){fscanf(F,"%d",&nch);champ=malloc(sizeof(float)*nch*gw*gh);for(int i=0;i<nch*gw*gh;i++)fscanf(F,"%f",&champ[i]);}
    else if(!strcmp(m,"assez"))fscanf(F,"%d",&ASSEZ);
    else if(!strcmp(m,"boules"))fscanf(F,"%f",&BALAI);
    else if(!strcmp(m,"debut")){char g[300];fscanf(F,"%299s",g);FILE*P=fopen(g,"r");while(npre<15900&&fscanf(P,"%d",&PRE[npre])==1)npre++;fclose(P);}
    else if(!strcmp(m,"jalon")){fscanf(F,"%f%f%f%d%d%d%d%f",&J[nj].x,&J[nj].y,&J[nj].r,&J[nj].dashs,&J[nj].pris,&J[nj].sol,&J[nj].froid,&J[nj].vy);nj++;}
    else if(!strcmp(m,"trace")){fscanf(F,"%d",&ng);GX=malloc(ng*4);GY=malloc(ng*4);GK=malloc(ng*4);for(int i=0;i<ng;i++)fscanf(F,"%f%f%d",&GX[i],&GY[i],&GK[i]);}
    else if(!strcmp(m,"elan"))fscanf(F,"%f",&poidsElan); else if(!strcmp(m,"maxt"))fscanf(F,"%d",&maxt); else if(!strcmp(m,"garde"))fscanf(F,"%d",&GARDE); else if(!strcmp(m,"fin"))fscanf(F,"%d",&FINM);} fclose(F);
  for(int i=0;i<nent;i++)if(ent[i].t==E_FIRE||ent[i].t==E_POUSSIERE)feuactif=1; if(rythme())feuactif=1;
  N=malloc(sizeof(Noeud)*(size_t)PLEIN);H=malloc(4*CAP); static int best[16000];int nbest=0;float qual=-1; long images=0;int gagnes=0,tours=0; double der=t0;
  bool greffee=false; if(getenv("GREFFE")){      // la greffe : l'ancienne solution de cette etape, retouchee, a partir du nouveau debut
    static int SG[24][16000],nsg[24]; int ns=0; FILE*P=fopen(getenv("GREFFE"),"r"); int l; if(P){while(ns<12&&fscanf(P,"%d",&l)==1&&l>0&&l<15900){for(int i=0;i<l;i++)if(fscanf(P,"%d",&SG[ns][i])!=1)l=i; nsg[ns++]=l;} fclose(P);}
    static Etat s0; naitre(&s0); for(int i=0;i<npre;i++)pas(&s0,PRE[i]); s0.stage=0; int bases=ns; double tg=tps(),lg=fmin(16,lim*.8); static int U[16000],V[16000],T[16000];
    while(ns&&tps()-tg<lg&&!(gagnes>=ASSEZ||(gagnes&&qual>.93f))){ int q=al(ns),d=al(3)?al(31)-15:al(5)-2,n=0; if(q>=bases)d=0;
      for(int i=0;i<-d;i++)U[n++]=al(2)?0:SG[q][0]&~(PJ|PX|KDM); for(int i=d>0?d:0;i<nsg[q]&&n<9000;i++)U[n++]=SG[q][i]; if(n<1)continue;
      int m; if(al(5)==0){memcpy(V,U,n*4);m=n;}else{m=muter(U,n,V); if(al(3)==0){memcpy(U,V,m*4);m=muter(U,m,V);}} static Etat s; s=s0; tours=-1;
      for(int i=0;i<m;i++){int av=s.dashes;pas(&s,V[i]);images++; if(s.dead||(GARDE&&!s.tient))break; jalon(&s,av);
        if(s.won){ if(s.stage>=nj&&(FINM<0||FINM==s.cold)&&npre+i+1<15900){memcpy(T,PRE,npre*4);memcpy(T+npre,V,(i+1)*4);int L=npre+i+1,r=jouer(T,L);if(r<=0)faux++;else{prolonger(T,L,r);L=r;float z=.3f*solide(T,L,40)+.7f*note2(T,L,40)-L*.00005f;gagnes++;
              if(z>qual){qual=z;memcpy(best,T,L*4);nbest=L;int c=ns<24?ns++:bases+al(24-bases);memcpy(SG[c],V,(i+1)*4);nsg[c]=i+1;}}} break;} } }
    greffee=gagnes>=8; printf("greffe : %d gagnants, solidite %.2f, %.1f s\n",gagnes,qual,tps()-tg); if(tours<0)tours=0; }
  while(!greffee&&tps()-t0<lim&&!(gagnes>=ASSEZ||(gagnes&&qual>.93f))){ tours++; finesse=(int[]){8,6,10,5}[tours&3]; phase=(int[]){12,8,20}[tours%3]; nn=0;memset(H,-1,4*CAP); Etat s;naitre(&s);for(int i=0;i<npre;i++)pas(&s,PRE[i]);s.stage=0;short z4[4]={0};ajouter(&s,-1,z4,z4,0,0); float rec=1e9; int gt=0; double tt=tps(); long dernier=0,it=0;
    int tris=0,stag=0;float recav=1e9; while(tps()-t0<lim&&gt<12&&it-dernier<900000){ it++;
      if(nn>PLEIN-50){trier();tris++;if(rec>=recav-15)stag++;else stag=0;recav=rec;if(stag>=6||nn>PLEIN*3/4)break;}
      int K=(int[]){1,2,4,16,64,200}[al(6)],b=-1;float bs=1e9;for(int i=0;i<K;i++){int q=al(4)==0&&nn>2000?nn-1-al(2000):al(nn);float x=N[q].score+(N[q].s.stage?-400*N[q].s.stage:0)+6*N[q].vus;if(x<bs){bs=x;b=q;}}
      N[b].vus++; for(int rep=0;rep<3;rep++){ short n[4]={0},k[4]={0};s=N[b].s;int t=N[b].t,g=geste(&s,n,k); short on[4]={0};int fini=0;
        for(int a=0;a<g&&!fini;a++)for(int i=0;i<n[a];i++){int av=s.dashes;pas(&s,i?k[a]&~(PJ|PX|KDM):k[a]);images++;t++;on[a]=i+1; if(s.dead||(GARDE&&!s.tient)){fini=1;break;} jalon(&s,av);
          if(s.won){if(s.stage>=nj&&(FINM<0||FINM==s.cold)){int T[16000],l=chemin(b,on,k,a+1,T);int r=jouer(T,l);if(r<=0)faux++;if(r>0){prolonger(T,l,r);l=r;float q=.3f*solide(T,l,40)+.7f*note2(T,l,40)-l*.00005f;gagnes++;gt++;if(q>qual){qual=q;memcpy(best,T,l*4);nbest=l;}}}fini=1;break;}
          if((i%4==3||i==n[a]-1)){int id=ajouter(&s,b,on,k,a+1,t);if(id>=0)dernier=it;float d=dist(&s)-400*s.stage;if(d<rec-15){rec=d;der=tps();}}}}
    }
    int bi=0;for(int i=1;i<nn;i++)if(dist(&N[i].s)-400*N[i].s.stage<dist(&N[bi].s)-400*N[bi].s.stage)bi=i;
    {static float pres=1e9; float d=dist(&N[bi].s)-400*N[bi].s.stage; if(!nbest&&d<pres){pres=d;int T[16000],l=chemin(bi,NULL,NULL,0,T);char nom[600];snprintf(nom,600,"%s.pres",v[5]);FILE*G=fopen(nom,"w");for(int i=0;i<l;i++)fprintf(G,"%d ",T[i]);fclose(G);}}
    printf("tour %d (%d tris) : %.0f s, %.1f M images, %d situations, %d gagnants, solidite %.2f, plus pres %.0f (%d,%d) jalon %d elans %d faux %ld\n",tours,tris,tps()-t0,images/1e6,nn,gagnes,qual,dist(&N[bi].s),N[bi].s.x,N[bi].s.y,N[bi].s.stage,N[bi].s.dashes,faux);fflush(stdout);}
  // ameliorer la tolerance : de petites retouches, gardees si elles rendent le trajet plus solide
  if(nbest){qual=solide(best,nbest,300);double t1=tps();while(tps()-t1<fmin(8,lim)&&qual<.995f){int V[16000];int l=secouer(best,nbest,V);int r=jouer(V,l);if(r<=0)continue;prolonger(V,l,r);l=r;float q=solide(V,l,40);if(q>=qual){q=solide(V,l,300);if(q>qual){qual=q;nbest=l;memcpy(best,V,l*4);}}}
    F=fopen(v[5],"w");for(int i=0;i<nbest;i++)fprintf(F,"%d ",best[i]);fclose(F);}
  printf("%s %d images, solidite %.2f, %d gagnants, %.1f M images en %.0f s\n",nbest?"GAGNE":"RATE",nbest,qual,gagnes,images/1e6,tps()-t0);return 0;}
