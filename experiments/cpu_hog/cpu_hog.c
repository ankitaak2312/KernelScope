#include <stdio.h>
#include <unistd.h>

int main(void) {
    printf("cpu_hog pid %d\n", getpid());
    fflush(stdout);
    volatile unsigned long x = 0;
    while (1) {
        x++;
    }
    return 0;
}
