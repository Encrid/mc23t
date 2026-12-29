#include <stdlib.h>
#include <string.h>

int main(int count, char **words)
{
    size_t room = 4;
    size_t past = count > 1 && !strcmp(words[1], "past") ? 1 : 0;
    unsigned char *block = malloc(room);
    int last;

    if (!block)
        return (2);
    memset(block, 1, room + past);
    last = block[room - 1];
    free(block);
    return (last == 1 ? 0 : 3);
}
