// madeline.h : les mouvements de Madeline, refaits en C pour chercher des milliers de fois plus vite que dans le jeu.
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdbool.h>
#include <stdint.h>
#define DT 0.0166667f
#define MAXG 1024
enum {KR=1,KL=2,KU=4,KD=8,KJ=16,KX=32,KG=64,PJ=128,PX=256,KDM=512};   // touches tenues ; PJ, PX : appui tout neuf ; KDM : dash accroupi
enum {NORMAL,CLIMB,DASH,LAUNCH,PLUME,REVE,BULLE,ROUGE,ECRASE,NAGE,ELAN,PRISE,FRONDE};
enum {E_SPIKE_U,E_SPIKE_D,E_SPIKE_L,E_SPIKE_R,E_SPINNER,E_REFILL,E_BOUNCE,E_TOGGLE,E_FIRE,E_BUMPER,E_ICE,E_BARRIER,E_BOOSTER,E_SPRING_U,E_SPRING_L,E_SPRING_R,E_JT,E_SOLID,E_REFILL2,E_KILL,E_ICEWALL,E_LAVE,E_SANDWICH,E_DASHBLOC,E_PLUME,E_CASS,E_BUT,E_BOUTON,E_ZIP,E_ECHANGE,E_REVE,E_ETOILE,E_CHUTE,E_POUSSIERE,E_BULLE,E_MOTEUR,E_GRILLE,E_VENT,E_OSHIRO,E_KEVIN,E_EAU,E_CHAMP,E_ELAN,E_PIQ,E_NEIGE,E_POISSON,E_MEDUSE,E_FILET,E_OISEAU,E_ECLAIR,E_LUNE,E_RIVALE,E_BOITE};
typedef struct {int t; float x,y,w,h,a,b,c; int n; float nx[24],ny[24],cum[24];} Ent;      // un objet de la salle (ne change pas)
typedef struct {float x,y,mx,my,speed,dx,dy,tm,wind; int8_t st; bool col; float lx,ly;} Bloc; // un bloc rebondissant
typedef struct {int x,y; float mx,my,add,sk,sp; int t; int8_t st; bool off;} Plat;      // plateforme mobile ou nuage
#ifndef MB
#define MB 14        // blocs mobiles ; compile aussi en grand (chercher_g) pour les tres longues salles
#define MR 40
#endif
#define MPO 12       // poissons-ballons (Farewell)
typedef struct {double x,y; float ax,ay,hs,ly,hx; float ph,tg; int8_t st,nh,ne;} Pois;
#ifndef MME
#define MME 4        // meduses (Farewell)
#endif
typedef struct {int x,y; float rx,ry,vx,vy,hf,ng,gr,ch; bool bub,mort; float lx,ly,lt,px,py;} Med;
#ifndef MLU
#define MLU 12       // groupes de blocs de lune (Farewell)
#endif
typedef struct {float yL,sT,dE,ex,ey; int8_t dx,dy,loin; short ox,oy;} Lune;
#define MQ 32        // piques de poussiere (chapitre 3)
typedef struct {
  int x,y; float rx,ry,vx,vy; int8_t st,face,dashes,moveX,forceX,wallDir,hopWait,wallBoostDir,lastClimb,trig; bool ground,wasGround,duck,autoJump,dead,won,dashGround,cold,launched,ldj,ldx; int8_t stage;
  float grace,varT,varV,dashCd,refCd,atk,slideT,sta,maxFall,forceT,boostT,retT,retV,hopV,noMove,autoT,ddx,ddy,bdx,bdy,aimx,aimy,coT; int8_t coS;
  float llx,lly,lcx,lcy,liftT; int freeze; int im; float bufJ,bufX; bool demo; int hopSolid; int hsx,hsy;
  float feu,fmul,lave,cam; bool neuve,laveDort; uint8_t mort_; short rvk; int temps; float bt; short bi; int8_t ci; short rub[8]; float rt[MR]; Bloc b[MB]; float tcd[MR]; uint64_t casse; int8_t gelR; short pk; bool roule; short porte; int8_t miS[6]; int8_t oN,oA; int8_t elI; short elT,elW; int8_t elS; float elX,elY,aprX,elC; bool apr; short miT[6]; Plat p[4]; float revT; bool revSaut,evDash; uint16_t bou; float vent,ventB,ventY,ventYB,abri,camx,ox,oy,oOff,oV,oAp; float taux,retard,kx[5],ky[5]; int8_t kdx[5],kdy[5],kn,kcx,kcy; bool kpret; short oT; int8_t oE; short bulT; uint8_t bul; int bulE; int cas,onde; bool hb,vol0; short volN,volW; float volT,volL,volX,volY;
  uint8_t qlo[MQ],qhi[MQ],qa[MQ],qb[MQ],qvl[MQ],qvh[MQ]; bool qan[MQ]; short qt[MQ],qi[MQ];
  Pois po[MPO];
  struct {float x,y,vx,vy,tx,ty,ac,at,t,dur,ax,ay,bx,by,cx,cy; int8_t st,ph,seg,nd;} oi;     // l'oiseau-catapulte
  int8_t elB; float hor;     // l'horloge de la salle, en images (arretee pendant les arrets, a 80 % pendant l'elan de l'oiseau)
  Med me[MME]; int8_t tient,pkN,cy,an; uint8_t at; float minH,gbT,gbY,pvx,pvy,pvT; bool hcd,wUp; short tvent;     // la meduse tenue (1 + numero), et ce qu'elle garde en memoire pendant la prise
  Lune lu[MLU];     // enfoncement, minuterie, recul apres un dash, et decalage du moment
  uint8_t fuite; int8_t nE; bool nC; float nx,ny,nY,nS,nR;      // la boule de neige du chapitre 4
#ifdef CHASSE
  int rh[192][2]; int rn;     // les 3 dernieres secondes de Madeline : ses doubles malefiques les rejouent
#endif
} Etat;
extern int gx,gy,gw,gh; extern uint8_t grille[MAXG][MAXG]; extern Ent ent[1500]; extern int nent; extern int RX,RY,RW,RH,TX,TY,TW,TH; extern int maxdash,norefill,CDB;
extern int npo,ipo[MPO]; extern int nme,ime[MME]; extern int noi,ioi[8]; extern int nec,iec[128]; extern float ECLAIR0; extern int ATTENDRE; extern float phB[8]; int nb_blocs(void); bool aCassette(void); int phaseCass(const Etat*s); void charger(const char*f); void naitre(Etat*s); void pas(Etat*s,int k);
