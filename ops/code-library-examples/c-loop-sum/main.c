#include <stdio.h>

int main(void)
{
    const int n = 10;
    int total = 0;

    /* Add the integers from 1 through n. */
    for (int i = 1; i <= n; i++) {
        total += i;
    }

    printf("1 + 2 + ... + %d = %d\n", n, total);
    return 0;
}
