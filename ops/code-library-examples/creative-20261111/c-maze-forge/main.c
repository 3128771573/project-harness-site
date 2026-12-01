/* Maze Forge: iterative DFS generation, BFS shortest route, portable SVG output.
   Build: cc main.c -std=c11 -Wall -Wextra -O2 -o maze
   Run: ./maze 39 25 73 maze.svg   (width/height must be odd, 5..99) */
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <errno.h>

#define MAX_CELLS (99 * 99)
static unsigned char wall[MAX_CELLS], route[MAX_CELLS];
static int stack[MAX_CELLS], parent[MAX_CELLS], queue[MAX_CELLS];
static uint32_t random_state;
static uint32_t next_random(void) {
    random_state ^= random_state << 13;
    random_state ^= random_state >> 17;
    random_state ^= random_state << 5;
    return random_state;
}
static int parse_number(const char *s, long min, long max, long *value) {
    char *end; long n;
    errno = 0; n = strtol(s, &end, 10);
    if (errno || !*s || *end || n < min || n > max) return 0;
    *value = n; return 1;
}
static void generate(int w, int h) {
    int top = 0;
    const int dx[] = {2, -2, 0, 0}, dy[] = {0, 0, 2, -2};
    for (int i = 0; i < w*h; i++) wall[i] = 1;
    stack[0] = w + 1; wall[stack[0]] = 0;
    while (top >= 0) {
        int p = stack[top], choices[4], count = 0;
        for (int d = 0; d < 4; d++) {
            int x = p % w + dx[d], y = p / w + dy[d];
            if (x > 0 && x < w-1 && y > 0 && y < h-1 && wall[y*w+x])
                choices[count++] = y*w+x;
        }
        if (!count) { top--; continue; }
        int q = choices[next_random() % (uint32_t)count];
        wall[q] = wall[(p+q)/2] = 0; stack[++top] = q;
    }
}
static int solve(int w, int h) {
    int begin = w+1, end = (h-2)*w+w-2, head = 0, tail = 0;
    for (int i = 0; i < w*h; i++) { parent[i] = -1; route[i] = 0; }
    parent[begin] = begin; queue[tail++] = begin;
    while (head < tail && parent[end] == -1) {
        int p = queue[head++], x = p%w, y = p/w;
        int nx[] = {x+1,x-1,x,x}, ny[] = {y,y,y+1,y-1};
        for (int d = 0; d < 4; d++) {
            if (nx[d] < 0 || nx[d] >= w || ny[d] < 0 || ny[d] >= h) continue;
            int q = ny[d]*w+nx[d];
            if (!wall[q] && parent[q] == -1) { parent[q] = p; queue[tail++] = q; }
        }
    }
    if (parent[end] == -1) return -1;
    int steps = 0;
    for (int p = end; p != begin; p = parent[p]) { route[p] = 1; steps++; }
    route[begin] = 1; return steps;
}
static int save_svg(const char *name, int w, int h, int steps, long seed) {
    FILE *out = fopen(name, "wb");
    if (!out) { perror("Cannot write SVG"); return 0; }
    int width = w*18+80, height = h*18+160;
    fprintf(out, "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"%d\" height=\"%d\" viewBox=\"0 0 %d %d\">", width,height,width,height);
    fprintf(out, "<rect width=\"100%%\" height=\"100%%\" fill=\"#0d1721\"/><text x=\"40\" y=\"42\" fill=\"#a5e8cd\" font-family=\"monospace\" font-size=\"13\" letter-spacing=\"3\">HARNESS / MAZE FORGE</text>");
    fprintf(out, "<text x=\"40\" y=\"72\" fill=\"#eef3f7\" font-family=\"sans-serif\" font-size=\"22\">One way through the unknown.</text>");
    for (int p = 0; p < w*h; p++) {
        const char *color = wall[p] ? "#34495c" : route[p] ? "#e9c879" : "#152532";
        if (p == w+1) color = "#8ee3bd";
        if (p == (h-2)*w+w-2) color = "#ff8e94";
        fprintf(out, "<rect x=\"%d\" y=\"%d\" width=\"16\" height=\"16\" rx=\"2\" fill=\"%s\"/>",40+(p%w)*18,100+(p/w)*18,color);
    }
    fprintf(out, "<text x=\"40\" y=\"%d\" fill=\"#91a6b7\" font-family=\"monospace\" font-size=\"12\">SEED %ld / %d x %d / SHORTEST ROUTE %d STEPS</text></svg>",height-25,seed,w,h,steps);
    int failed = ferror(out); if (fclose(out) != 0) failed = 1;
    if (failed) { fprintf(stderr,"Could not finish SVG output.\n"); return 0; }
    return 1;
}
int main(int argc, char **argv) {
    long w = 39, h = 25, seed = 73;
    if (argc != 1 && argc != 5) { fprintf(stderr,"Usage: maze [odd-width odd-height seed output.svg]\n"); return 2; }
    if (argc == 5 && (!parse_number(argv[1],5,99,&w) || !parse_number(argv[2],5,99,&h) || !parse_number(argv[3],1,2147483647L,&seed) || !(w%2) || !(h%2))) {
        fprintf(stderr,"Use odd dimensions 5..99 and seed 1..2147483647.\n"); return 2;
    }
    random_state = (uint32_t)seed; generate((int)w,(int)h);
    int steps = solve((int)w,(int)h);
    if (steps < 0) { fprintf(stderr,"No path found.\n"); return 1; }
    for (int y = 0; y < h; y++) {
        for (int x = 0; x < w; x++) {
            int p = (int)(y*w+x);
            putchar(p == w+1 ? 'S' : p == (h-2)*w+w-2 ? 'E' : wall[p] ? '#' : route[p] ? '.' : ' ');
        }
        putchar('\n');
    }
    const char *name = argc == 5 ? argv[4] : "maze.svg";
    if (!save_svg(name,(int)w,(int)h,steps,seed)) return 1;
    printf("Seed: %ld | shortest route: %d steps | SVG: %s\n",seed,steps,name);
    return 0;
}
