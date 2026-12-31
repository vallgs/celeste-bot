/* Celeste Classic (la version PICO-8 cachee dans Celeste) recopie en C, et une recherche du chemin de chaque salle.
   Le mini-jeu d'origine : Copyright (c) 2018 Noel Berry, licence MIT (voir pico8/LICENSE).

   Le jeu tourne a 30 images par seconde. A chaque image, on essaie toutes les touches utiles, on garde les situations
   jamais vues, et on s'arrete des que Madeline sort par le haut (ou touche le drapeau, dans la derniere salle).

   cc -O2 -o classique classique.c -lm
   ./classique carte.txt <salle 0-30> <elans 1 ou 2>     ->  une ligne "touches x images" par changement            */
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum { GAUCHE = 1, DROITE = 2, HAUT = 4, BAS = 8, SAUT = 16, ELAN = 32 };
enum { JOUEUR = 1, NAISSANCE, RESSORT, BALLON, FRIABLE, FAUX_MUR, PLATEFORME, GRAND_COFFRE, ORBE, DRAPEAU };
#define MAX_OBJETS 40

typedef struct {
    float x, y, vx, vy, rx, ry, depart, dernier;
    int8_t hx, hy, hw, hh, delai, cache_dans, cache_pour, sens;
    uint8_t type, visible, solides, etat;       /* etat : celui du bloc friable, du coffre ; image du ressort */
} Objet;

typedef struct {
    Objet o[MAX_OBJETS];
    int n, joueur;                              /* joueur : son numero, ou -1 */
    int8_t gele, elans_max, pause;
    /* l'etat propre au joueur */
    int8_t p_saut, p_elan, grace, tampon, elans, t_elan, gauche;
    int16_t t_effet;
    float cx, cy, ax, ay;
    int8_t fini, mort, doute;
} Monde;

static uint8_t carte[64][128];
static int salle_x, salle_y;
static const char *GFF =
    "0000000000000000000000000000000004020000000000000000000200000000"
    "0303030303030303040404020200000003030303030303030404040202020202"
    "0000131313130202030202020202020200001313131302020402020202020202"
    "0000131313130004040202020202020200001313131300000002020202020202";
static uint8_t drapeaux[256];

static int chiffre(char c) { return c <= '9' ? c - '0' : (c | 32) - 'a' + 10; }
static float vers(float v, float but, float pas) { return v > but ? fmaxf(v - pas, but) : fminf(v + pas, but); }
static int signe(float v) { return v > 0 ? 1 : v < 0 ? -1 : 0; }
static int tuile(int i, int j) { return carte[salle_y * 16 + j][salle_x * 16 + i]; }

static int tuiles(int x, int y, int w, int h, int bit) {
    int i0 = x < 0 ? 0 : x / 8, j0 = y < 0 ? 0 : y / 8;
    for (int i = i0; i <= 15 && i * 8 <= x + w - 1; i++)
        for (int j = j0; j <= 15 && j * 8 <= y + h - 1; j++)
            if (drapeaux[tuile(i, j)] >> bit & 1) return 1;
    return 0;
}

static int piquants(int x, int y, int w, int h, float vx, float vy) {
    int i0 = x < 0 ? 0 : x / 8, j0 = y < 0 ? 0 : y / 8;
    for (int i = i0; i <= 15 && i * 8 <= x + w - 1; i++)
        for (int j = j0; j <= 15 && j * 8 <= y + h - 1; j++) {
            int t = tuile(i, j);
            if (t == 17 && ((((y + h - 1) % 8 + 8) % 8 >= 6) || y + h == j * 8 + 8) && vy >= 0) return 1;
            if (t == 27 && ((y % 8 + 8) % 8 <= 2) && vy <= 0) return 1;
            if (t == 43 && ((x % 8 + 8) % 8 <= 2) && vx <= 0) return 1;
            if (t == 59 && ((((x + w - 1) % 8 + 8) % 8 >= 6) || x + w == i * 8 + 8) && vx >= 0) return 1;
        }
    return 0;
}

static int touche(Monde *m, int a, int type, float ox, float oy) {
    Objet *p = &m->o[a];
    for (int i = 0; i < m->n; i++) {
        Objet *q = &m->o[i];
        if (q->type == type && i != a && q->visible && q->x + q->hx + q->hw > p->x + p->hx + ox
            && q->y + q->hy + q->hh > p->y + p->hy + oy && q->x + q->hx < p->x + p->hx + p->hw + ox
            && q->y + q->hy < p->y + p->hy + p->hh + oy)
            return i;
    }
    return -1;
}

static int solide(Monde *m, int a, int ox, int oy) {
    Objet *p = &m->o[a];
    if (oy > 0 && touche(m, a, PLATEFORME, ox, 0) < 0 && touche(m, a, PLATEFORME, ox, oy) >= 0) return 1;
    return tuiles((int)p->x + p->hx + ox, (int)p->y + p->hy + oy, p->hw, p->hh, 0)
        || touche(m, a, FRIABLE, ox, oy) >= 0 || touche(m, a, FAUX_MUR, ox, oy) >= 0;
}

static int glace(Monde *m, int a, int ox, int oy) {
    Objet *p = &m->o[a];
    return tuiles((int)p->x + p->hx + ox, (int)p->y + p->hy + oy, p->hw, p->hh, 4);
}

static void bouger_x(Monde *m, int a, int n, int debut) {
    Objet *p = &m->o[a];
    if (!p->solides) { p->x += n; return; }
    int pas = signe(n);
    for (int i = debut; i <= abs(n); i++) {
        if (solide(m, a, pas, 0)) { p->vx = p->rx = 0; break; }
        p->x += pas;
    }
}

static void bouger(Monde *m, int a) {
    Objet *p = &m->o[a];
    p->rx += p->vx;
    int n = (int)floorf(p->rx + 0.5f);
    p->rx -= n;
    bouger_x(m, a, n, 0);
    p->ry += p->vy;
    n = (int)floorf(p->ry + 0.5f);
    p->ry -= n;
    if (!p->solides) { p->y += n; return; }
    int pas = signe(n);
    for (int i = 0; i <= abs(n); i++) {
        if (solide(m, a, 0, pas)) { p->vy = p->ry = 0; break; }
        p->y += pas;
    }
}

static int creer(Monde *m, int type, float x, float y) {
    int k = 0;
    while (k < m->n && m->o[k].type) k++;
    k = m->n;                                   /* toujours a la fin, comme dans le jeu */
    if (k == MAX_OBJETS) exit(3);
    m->n++;
    Objet *p = &m->o[k];
    memset(p, 0, sizeof *p);
    p->type = type; p->visible = p->solides = 1; p->x = x; p->y = y; p->hw = p->hh = 8;
    return k;
}

static void casser(Monde *m, int a) {
    if (m->o[a].etat) return;
    m->o[a].etat = 1;
    m->o[a].delai = 15;
    int r = touche(m, a, RESSORT, 0, -1);
    if (r >= 0) m->o[r].cache_dans = 15;
}

static void joueur(Monde *m, int a, int t) {
    Objet *p = &m->o[a];
    if (m->pause) return;
    int sens = t & DROITE ? 1 : t & GAUCHE ? -1 : 0;
    if (piquants((int)p->x + p->hx, (int)p->y + p->hy, p->hw, p->hh, p->vx, p->vy) || p->y > 128) { m->mort = 1; return; }
    int sol = solide(m, a, 0, 1), sur_glace = glace(m, a, 0, 1);
    int saut = (t & SAUT) && !m->p_saut;
    m->p_saut = !!(t & SAUT);
    if (saut) m->tampon = 4; else if (m->tampon > 0) m->tampon--;
    int elan = (t & ELAN) && !m->p_elan;
    m->p_elan = !!(t & ELAN);
    if (sol) { m->grace = 6; if (m->elans < m->elans_max) m->elans = m->elans_max; }
    else if (m->grace > 0) m->grace--;
    m->t_effet--;
    if (m->t_elan > 0) {
        m->t_elan--;
        p->vx = vers(p->vx, m->cx, m->ax);
        p->vy = vers(p->vy, m->cy, m->ay);
    } else {
        float accel = !sol ? 0.4f : sur_glace ? 0.05f : 0.6f;
        if (fabsf(p->vx) > 1) p->vx = vers(p->vx, signe(p->vx), 0.15f);
        else p->vx = vers(p->vx, sens, accel);
        if (p->vx != 0) m->gauche = p->vx < 0;
        float chute = 2, poids = 0.21f;
        if (fabsf(p->vy) <= 0.15f) poids *= 0.5f;
        if (sens && solide(m, a, sens, 0) && !glace(m, a, sens, 0)) chute = 0.4f;
        if (!sol) p->vy = vers(p->vy, chute, poids);
        if (m->tampon > 0) {
            if (m->grace > 0) { m->tampon = m->grace = 0; p->vy = -2; }
            else {
                int mur = solide(m, a, -3, 0) ? -1 : solide(m, a, 3, 0) ? 1 : 0;
                if (mur) { m->tampon = 0; p->vy = -2; p->vx = -mur * 2; }
            }
        }
        if (m->elans > 0 && elan) {
            m->elans--;
            m->t_elan = 4; m->t_effet = 10;
            int v = t & HAUT ? -1 : t & BAS ? 1 : 0;
            const float plein = 5, demi = 5 * 0.70710678118f;
            if (sens && v) { p->vx = sens * demi; p->vy = v * demi; }
            else if (sens) { p->vx = sens * plein; p->vy = 0; }
            else if (v) { p->vx = 0; p->vy = v * plein; }
            else { p->vx = m->gauche ? -1 : 1; p->vy = 0; }
            m->gele = 2;
            m->cx = 2 * signe(p->vx); m->cy = 2 * signe(p->vy);
            m->ax = m->ay = 1.5f;
            if (p->vy < 0) m->cy *= 0.75f;
            if (p->vy != 0) m->ax *= 0.70710678118f;
            if (p->vx != 0) m->ay *= 0.70710678118f;
        }
    }
    if (p->y < -4 && salle_y * 8 + salle_x < 30) m->fini = 1;
}

/* Une image du jeu, a partir de l'objet numero "premier". */
static void image_depuis(Monde *m, int t, int premier) {
    if (m->gele > 0) { if (--m->gele) return; premier = m->n; }     /* a la derniere image figee, il redessine deja */
    for (int i = premier; i < m->n && !m->mort && !m->fini; i++) {
        Objet *p = &m->o[i];
        if (!p->type) continue;
        bouger(m, i);
        int h;
        switch (p->type) {
        case JOUEUR: joueur(m, i, t); break;
        case NAISSANCE:
            if (p->etat == 0) { if (p->y < p->depart + 16) { p->etat = 1; p->delai = 3; } }
            else if (p->etat == 1) {
                p->vy += 0.5f;
                if (p->vy > 0 && p->delai > 0) { p->vy = 0; p->delai--; }
                if (p->vy > 0 && p->y > p->depart) { p->y = p->depart; p->vx = p->vy = 0; p->etat = 2; p->delai = 5; }
            } else if (--p->delai < 0) {
                float x = p->x, y = p->y;
                p->type = 0;
                int k = creer(m, JOUEUR, x, y);
                m->o[k].hx = 1; m->o[k].hy = 3; m->o[k].hw = 6; m->o[k].hh = 5;
                m->joueur = k; m->elans = m->elans_max;
            }
            break;
        case RESSORT:                           /* etat : 0 detendu (visible), 1 ecrase, 2 cache */
            if (p->cache_pour > 0) { if (--p->cache_pour <= 0) { p->etat = 0; p->delai = 0; } }
            else if (p->etat == 0) {
                h = touche(m, i, JOUEUR, 0, 0);
                if (h >= 0 && m->o[h].vy >= 0) {
                    p->etat = 1;
                    m->o[h].y = p->y - 4; m->o[h].vx *= 0.2f; m->o[h].vy = -3;
                    m->elans = m->elans_max;
                    p->delai = 10;
                    int f = touche(m, i, FRIABLE, 0, 1);
                    if (f >= 0) casser(m, f);
                }
            } else if (p->delai > 0 && --p->delai <= 0) p->etat = 0;
            if (p->cache_dans > 0 && --p->cache_dans <= 0) { p->cache_pour = 60; p->etat = 2; }
            break;
        case BALLON:                            /* il oscille de 2 pixels, au hasard : on exige que ca marche a coup sur */
            if (p->etat == 0) {
                p->y = p->depart - 2; h = touche(m, i, JOUEUR, 0, 0);
                p->y = p->depart + 2; int b = touche(m, i, JOUEUR, 0, 0);
                p->y = p->depart;
                if (m->elans < m->elans_max && (h >= 0 || b >= 0)) {
                    if (h < 0 || b < 0) m->doute = 1;
                    m->elans = m->elans_max; p->etat = 1; p->delai = 60;
                }
            } else if (p->delai > 0) p->delai--; else p->etat = 0;
            break;
        case FRIABLE:
            if (p->etat == 0) {
                if (touche(m, i, JOUEUR, 0, -1) >= 0 || touche(m, i, JOUEUR, -1, 0) >= 0 || touche(m, i, JOUEUR, 1, 0) >= 0) casser(m, i);
            } else if (p->etat == 1) { if (--p->delai <= 0) { p->etat = 2; p->delai = 60; p->visible = 0; } }
            else if (--p->delai <= 0 && (p->visible = 1, h = touche(m, i, JOUEUR, 0, 0), p->visible = 0, h < 0)) { p->etat = 0; p->visible = 1; }
            break;
        case FAUX_MUR:
            p->hx = p->hy = -1; p->hw = p->hh = 18;
            h = touche(m, i, JOUEUR, 0, 0);
            if (h >= 0 && m->t_effet > 0) { m->o[h].vx = -signe(m->o[h].vx) * 1.5f; m->o[h].vy = -1.5f; m->t_elan = -1; p->type = 0; }
            p->hx = p->hy = 0; p->hw = p->hh = 16;
            break;
        case PLATEFORME:
            p->vx = p->sens * 0.65f;
            if (p->x < -16) p->x = 128; else if (p->x > 128) p->x = -16;
            if (touche(m, i, JOUEUR, 0, 0) < 0 && (h = touche(m, i, JOUEUR, 0, -1)) >= 0) bouger_x(m, h, (int)(p->x - p->dernier), 1);
            p->dernier = p->x;
            break;
        case ORBE:
            break;
        }
    }
    if (m->mort || m->fini || m->joueur < 0 || m->gele) return;     /* (rien ne se dessine quand tout est fige) */
    /* ce que le jeu fait en dessinant */
    for (int i = 0; i < m->n; i++) {
        Objet *p = &m->o[i];
        int h;
        if (p->type == GRAND_COFFRE && p->etat == 0) {
            h = touche(m, i, JOUEUR, 0, 8);
            if (h >= 0 && solide(m, h, 0, 1)) { m->pause = 1; m->o[h].vx = m->o[h].vy = 0; p->etat = 1; p->delai = 60; }
        } else if (p->type == GRAND_COFFRE && p->etat == 1) {
            if (--p->delai < 0) {
                p->etat = 2; m->pause = 0;
                int k = creer(m, ORBE, p->x + 4, p->y + 4);
                m->o[k].vy = -4; m->o[k].solides = 0;
            }
        } else if (p->type == ORBE) {
            p->vy = vers(p->vy, 0, 0.5f);
            if (p->vy == 0 && touche(m, i, JOUEUR, 0, 0) >= 0) { m->gele = 10; p->type = 0; m->elans_max = m->elans = 2; }
        } else if (p->type == DRAPEAU && touche(m, i, JOUEUR, 0, 0) >= 0) m->fini = 1;
    }
    Objet *j = &m->o[m->joueur];
    if (j->x < -1 || j->x > 121) { j->x = j->x < -1 ? -1 : 121; j->vx = 0; }
}

static void image(Monde *m, int t) { image_depuis(m, t, 0); }

static void ouvrir(Monde *m, int salle, int elans) {
    memset(m, 0, sizeof *m);
    salle_x = salle % 8; salle_y = salle / 8;
    m->joueur = -1; m->elans_max = elans;
    for (int tx = 0; tx < 16; tx++)
        for (int ty = 0; ty < 16; ty++) {
            int t = tuile(tx, ty), x = tx * 8, y = ty * 8, k;
            switch (t) {
            case 1: k = creer(m, NAISSANCE, x, 128); m->o[k].depart = y; m->o[k].vy = -4; m->o[k].solides = 0; break;
            case 18: creer(m, RESSORT, x, y); break;
            case 22: k = creer(m, BALLON, x, y); m->o[k].depart = y; m->o[k].hx = m->o[k].hy = -1; m->o[k].hw = m->o[k].hh = 10; break;
            case 23: creer(m, FRIABLE, x, y); break;
            case 64: k = creer(m, FAUX_MUR, x, y); m->o[k].hw = m->o[k].hh = 16; break;
            case 96: k = creer(m, GRAND_COFFRE, x, y); m->o[k].hw = 16; break;
            case 118: creer(m, DRAPEAU, x + 5, y); break;
            case 11: case 12: k = creer(m, PLATEFORME, x - 4, y); m->o[k].sens = t == 11 ? -1 : 1; m->o[k].solides = 0;
                m->o[k].hw = 16; m->o[k].dernier = x - 4; break;
            }
        }
}

/* ---------- La recherche ---------- */

/* Pour en garder des millions en memoire : le joueur, et pour chaque autre objet seulement ce qui change. */
#define MAX_PETITS 26
typedef struct {
    float x, y, vx, vy, rx, ry, cx, cy, ax, ay, t_effet;
    int num;
    int16_t horloge;                            /* les images vecues : les plateformes ne dependent que de ca */
    int8_t gele, elans_max, pause, p_saut, p_elan, grace, tampon, elans, t_elan, gauche, n, joueur;
    struct { uint8_t type, etat; int8_t delai, cache_dans, cache_pour; } o[MAX_PETITS];
    float orbe_y, orbe_vy;
} Petit;

static Monde modele;                            /* la salle a l'instant ou le joueur apparait */
static Objet plateformes[3000][MAX_PETITS];

static void ranger(const Monde *m, Petit *p, int num, int horloge) {
    const Objet *j = &m->o[m->joueur];
    memset(p, 0, sizeof *p);
    p->x = j->x; p->y = j->y; p->vx = j->vx; p->vy = j->vy; p->rx = j->rx; p->ry = j->ry;
    p->cx = m->cx; p->cy = m->cy; p->ax = m->ax; p->ay = m->ay; p->t_effet = m->t_effet;
    p->num = num; p->horloge = horloge;
    p->gele = m->gele; p->elans_max = m->elans_max; p->pause = m->pause; p->p_saut = m->p_saut; p->p_elan = m->p_elan;
    p->grace = m->grace; p->tampon = m->tampon; p->elans = m->elans; p->t_elan = m->t_elan; p->gauche = m->gauche;
    p->n = m->n; p->joueur = m->joueur;
    if (m->n > MAX_PETITS) exit(5);
    for (int i = 0; i < m->n; i++) {
        p->o[i].type = m->o[i].type; p->o[i].etat = m->o[i].etat; p->o[i].delai = m->o[i].delai;
        p->o[i].cache_dans = m->o[i].cache_dans; p->o[i].cache_pour = m->o[i].cache_pour;
        if (m->o[i].type == ORBE) { p->orbe_y = m->o[i].y; p->orbe_vy = m->o[i].vy; }
    }
}

static void sortir(const Petit *p, Monde *m) {
    *m = modele;
    Objet *j = &m->o[p->joueur];
    j->x = p->x; j->y = p->y; j->vx = p->vx; j->vy = p->vy; j->rx = p->rx; j->ry = p->ry;
    m->cx = p->cx; m->cy = p->cy; m->ax = p->ax; m->ay = p->ay; m->t_effet = (int)p->t_effet;
    m->gele = p->gele; m->elans_max = p->elans_max; m->pause = p->pause; m->p_saut = p->p_saut; m->p_elan = p->p_elan;
    m->grace = p->grace; m->tampon = p->tampon; m->elans = p->elans; m->t_elan = p->t_elan; m->gauche = p->gauche;
    m->n = p->n;
    for (int i = 0; i < p->n; i++) {
        Objet *o = &m->o[i];
        if (i >= modele.n) {                    /* l'orbe sortie du coffre */
            memset(o, 0, sizeof *o);
            o->hw = o->hh = 8; o->visible = 1; o->y = p->orbe_y; o->vy = p->orbe_vy;
            for (int k = 0; k < modele.n; k++) if (modele.o[k].type == GRAND_COFFRE) o->x = modele.o[k].x + 4;
        }
        o->type = p->o[i].type; o->etat = p->o[i].etat; o->delai = p->o[i].delai;
        o->cache_dans = p->o[i].cache_dans; o->cache_pour = p->o[i].cache_pour;
        if (o->type == FRIABLE) o->visible = o->etat != 2;
        if (o->type == PLATEFORME) { uint8_t t = o->type; *o = plateformes[p->horloge][i]; o->type = t; }
    }
}

typedef struct { int pere; uint8_t touches; } Noeud;
static Noeud *noeuds;
static int nb_noeuds, max_noeuds = 12000000;
static uint64_t *vus;
static uint64_t taille_vus = 1ull << 25;

static uint64_t meler(uint64_t h, int64_t v) { h ^= (uint64_t)v + 0x9e3779b97f4a7c15ull + (h << 6) + (h >> 2); return h * 0xff51afd7ed558ccdull ^ h >> 29; }

static uint64_t empreinte(Monde *m, int horloge) {
    Objet *j = &m->o[m->joueur];
    uint64_t h = 17;
    h = meler(h, (int)j->x); h = meler(h, (int)j->y);
    h = meler(h, lrintf(j->vx * 5)); h = meler(h, lrintf(j->vy * 5));
    h = meler(h, lrintf(j->ry * 2));
    h = meler(h, m->p_saut | m->p_elan << 1 | (m->grace > 0) << 2 | (m->tampon > 0) << 5 | m->elans << 8 | (m->t_elan > 0 ? m->t_elan : 0) << 10
              | m->gele << 13 | m->gauche << 17 | m->elans_max << 18 | m->pause << 20 | (m->t_effet > 0) << 21);
    for (int i = 0; i < m->n; i++) {
        Objet *p = &m->o[i];
        if (p->type == RESSORT || p->type == BALLON || p->type == FRIABLE || p->type == GRAND_COFFRE)
            h = meler(h, i * 1000 + p->etat * 100 + p->delai / 3 + (p->cache_pour > 0) * 7000 + (p->cache_dans > 0) * 9000);
        if (p->type == ORBE) h = meler(h, lrintf(p->y) + 77);
        if (!p->type) h = meler(h, 5000 + i);
    }
    return meler(h, horloge) | 1;
}

static int nouveau(uint64_t h) {
    uint64_t i = h & (taille_vus - 1);
    while (vus[i]) { if (vus[i] == h) return 0; i = (i + 1) & (taille_vus - 1); }
    vus[i] = h;
    return 1;
}

/* Pas plus de "place_par_case" situations par petit carre de l'ecran (et par etat des blocs, elans restants...). */
static uint16_t *par_case;
static int place_par_case = 400;

static int case_pleine(Monde *m, int horloge) {
    Objet *j = &m->o[m->joueur];
    uint64_t h = 99;
    h = meler(h, (int)(j->x + 64) / 4); h = meler(h, (int)(j->y + 64) / 4);
    h = meler(h, m->elans | m->elans_max << 3 | m->pause << 6);
    for (int i = 0; i < m->n; i++) if (m->o[i].type != RESSORT && m->o[i].type != FRIABLE) h = meler(h, m->o[i].type * 8 + m->o[i].etat + (m->pause ? m->o[i].delai * 100 : 0));
    h = meler(h, horloge / 12);
    uint16_t *c = &par_case[h & ((1 << 24) - 1)];
    if (*c >= place_par_case) return 1;
    ++*c;
    return 0;
}

int main(int argc, char **argv) {
    FILE *f = fopen(argv[1], "r");
    char *texte = malloc(20000);
    if (!f || fread(texte, 1, 16384, f) != 16384) return 2;
    for (int i = 0; i < 8192; i++) {            /* dans la moitie du bas, les deux chiffres sont echanges */
        int bas = i >= 4096;
        carte[i / 128][i % 128] = chiffre(texte[2 * i + bas]) * 16 + chiffre(texte[2 * i + 1 - bas]);
    }
    for (int i = 0; i < 128; i++) drapeaux[i] = chiffre(GFF[2 * i]) * 16 + chiffre(GFF[2 * i + 1]);
    int salle = atoi(argv[2]), elans = argc > 3 ? atoi(argv[3]) : 1, tenir = argc > 4 ? atoi(argv[4]) : 3, bavard = argc > 6;
    if (argc > 5) place_par_case = atoi(argv[5]);
    ouvrir(&modele, salle, elans);
    /* Quand on arrive de la salle d'avant, le jeu finit son tour de liste avec les objets de la nouvelle salle :
       ceux qui viennent apres la place qu'avait Madeline avancent deja d'une image. */
    char *arrivee = getenv("PLACE");
    if (arrivee) image_depuis(&modele, 0, atoi(arrivee) + 1);
    int attente = 0, horloge = 0;
    while (modele.joueur < 0) { image(&modele, 0); attente++; }
    for (int i = 0; i < modele.n; i++) horloge |= modele.o[i].type == PLATEFORME;
    if (horloge) {                              /* ou seront les plateformes a chaque instant */
        Monde m = modele;
        m.o[m.joueur].x = -999;
        for (int t = 0; t < 3000; t++) {
            memcpy(plateformes[t], m.o, sizeof(Objet) * MAX_PETITS);
            m.joueur = -1; m.o[modele.joueur].type = 0; m.gele = 0;
            image(&m, 0);
        }
    }
    if (argc > 4 && !strcmp(argv[4], "rejouer")) {      /* ./classique carte.txt salle elans rejouer < trajet : image par image */
        Monde m = modele;
        int images, touches;
        if (scanf("%d", &images) != 1) return 2;
        for (int t = 0; scanf("%d:%d", &images, &touches) == 2;)
            while (images-- > 0 && !m.mort && !m.fini) {
                image(&m, touches);
                Objet *j = &m.o[m.joueur];
                printf("%d %d %.0f %.0f %.4f %.4f elans %d gele %d%s%s\n", t++, touches, j->x, j->y, j->vx, j->vy, m.elans, m.gele,
                       m.mort ? " MORT" : "", m.fini ? " FINI" : "");
            }
        return 0;
    }
    noeuds = malloc(sizeof(Noeud) * (size_t)max_noeuds);
    vus = calloc(taille_vus, 8);
    par_case = calloc(1 << 24, 2);
    size_t place = 1 << 16, place2 = 1 << 16, n = 1, n2;
    Petit *ici = malloc(sizeof(Petit) * place), *apres = malloc(sizeof(Petit) * place2);
    ranger(&modele, &ici[0], 0, 0);
    noeuds[0].pere = -1; nb_noeuds = 1;
    uint8_t choix[64]; int nc = 0;
    for (int d = 0; d < 3; d++) for (int s = 0; s < 2; s++) choix[nc++] = (d == 1 ? GAUCHE : d == 2 ? DROITE : 0) | (s ? SAUT : 0);
    for (int d = 0; d < 3; d++) for (int v = 0; v < 3; v++) {
        if (!d && !v) continue;
        choix[nc++] = ELAN | (d == 1 ? GAUCHE : d == 2 ? DROITE : 0) | (v == 1 ? HAUT : v == 2 ? BAS : 0);
    }
    for (int t = 0; n && t < 800; t++) {
        n2 = 0;
        float haut = 999;
        for (size_t k = 0; k < n; k++) {
            for (int c = 0; c < nc; c++) {
                uint8_t touches = choix[c];
                if ((touches & ELAN) && (ici[k].p_elan || ici[k].elans <= 0 || ici[k].pause)) continue;
                Monde m;
                sortir(&ici[k], &m);
                int h = ici[k].horloge, joues = 0;
                while (joues < tenir && !m.mort && !m.doute && !m.fini) { h += !m.gele; image(&m, touches); joues++; }
                if (m.mort || m.doute || h > 2990) continue;
                if (m.fini && salle == 21 && m.elans_max < 2) continue;     /* le deuxieme elan est indispensable ensuite */
                if (m.fini) {
                    static uint8_t trajet[4000]; int l = 0;
                    for (int q = 0; q < joues; q++) trajet[l++] = touches;
                    for (int q = ici[k].num; q > 0; q = noeuds[q].pere) for (int z = 0; z < tenir; z++) trajet[l++] = noeuds[q].touches;
                    printf("%d", attente);
                    for (int a = l - 1; a >= 0;) { int b = a; while (b >= 0 && trajet[b] == trajet[a]) b--; printf(" %d:%d", a - b, trajet[a]); a = b; }
                    printf("\n");
                    fprintf(stderr, "salle %d : %d images, %d situations\n", salle, l, nb_noeuds);
                    return 0;
                }
                if (!nouveau(empreinte(&m, horloge ? h : 0)) || case_pleine(&m, horloge ? h : 0)) continue;
                if (nb_noeuds >= max_noeuds) { fprintf(stderr, "salle %d : trop de situations\n", salle); return 4; }
                if (n2 == place2) { place2 *= 2; apres = realloc(apres, sizeof(Petit) * place2); }
                noeuds[nb_noeuds] = (Noeud){ici[k].num, touches};
                ranger(&m, &apres[n2++], nb_noeuds++, h);
                if (m.o[m.joueur].y < haut) haut = m.o[m.joueur].y;
            }
        }
        Petit *x = ici; ici = apres; apres = x;
        size_t z = place; place = place2; place2 = z;
        n = n2;
        if (bavard && t % 10 == 0) fprintf(stderr, "image %d : %zu situations, au plus haut %.0f\n", t * tenir, n, haut);
    }
    fprintf(stderr, "salle %d : rien trouve (%d situations)\n", salle, nb_noeuds);
    return 1;
}
