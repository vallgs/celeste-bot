/* priorite.c : garde le fil principal du jeu en priorite "interface", comme une application ouverte depuis le Finder.
   .NET le remet sinon en priorite ordinaire, et n'importe quel programme charge (Spotify...) l'interrompt jusqu'a 10 ms.
   Ne lit et ne change rien dans le jeu : seulement l'ordre dans lequel macOS fait travailler les programmes.
   clang -O2 -arch x86_64 -dynamiclib -o outils_mac/priorite.dylib outils_mac/priorite.c */
#include <pthread.h>
#include <stdio.h>
#include <sys/qos.h>

static pthread_t principal;

static int regler(pthread_t fil, int regle, const struct sched_param *valeur) {
    if (pthread_equal(fil, principal)) {
        fprintf(stderr, "[priorite] demande ignoree pour le fil principal : %d\n", valeur ? valeur->sched_priority : -1);
        return 0;
    }
    return pthread_setschedparam(fil, regle, valeur);
}

__attribute__((used, section("__DATA,__interpose"))) static struct { const void *remplace, *origine; } liste[] = {
    {(const void *)regler, (const void *)pthread_setschedparam}};

__attribute__((constructor)) static void debut(void) {
    principal = pthread_self();
    int erreur = pthread_set_qos_class_self_np(QOS_CLASS_USER_INTERACTIVE, 0);
    fprintf(stderr, "[priorite] fil principal en priorite interface (erreur %d)\n", erreur);
}
