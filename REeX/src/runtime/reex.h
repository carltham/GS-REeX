/* REeX runtime: the memory manager. Trial version.
 *
 * Every object is created through reex_new() and freed when its reference
 * count drops to zero. When memory runs out, the reason is logged, the
 * application stops, and all its memory is released.
 *
 * SPDX-License-Identifier: GPL-2.0-or-later WITH eCos-exception-2.0
 */
#ifndef REEX_H
#define REEX_H

#include <fcntl.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <syslog.h>
#include <unistd.h>

typedef void (*reex_fn)(void);
typedef struct reex_class reex_class;

typedef struct reex_obj {
    const reex_class *cls;
    int32_t refs;
    struct reex_obj *prev, *next; /* list of all live objects */
} reex_obj;

struct reex_class {
    const char *name;
    const reex_class *parent;
    size_t size;
    void (*drop)(reex_obj *); /* releases this class's own object fields */
    const reex_fn *vt;        /* methods, indexed by method number */
};

static reex_obj *reex_live;
static size_t reex_used, reex_limit, reex_count;

static void reex_log(const char *msg, const char *where)
{
    fflush(stdout);
    fprintf(stderr, "REeX: %s in %s\n", msg, where);
    syslog(LOG_ERR, "REeX: %s in %s", msg, where);
}

/* Release all memory at once and stop. */
static _Noreturn void reex_stop(int code)
{
    reex_obj *o = reex_live;
    while (o) {
        reex_obj *next = o->next;
        free(o);
        o = next;
    }
    reex_live = NULL;
    reex_used = reex_count = 0;
    exit(code);
}

static _Noreturn void reex_fatal(const char *msg, const char *where)
{
    reex_log(msg, where);
    reex_stop(1);
}

static void reex_init(void)
{
    const char *s = getenv("REEX_MEMORY"); /* bytes allowed for objects */
    reex_limit = s ? (size_t)strtoull(s, NULL, 10) : (size_t)64 << 20;
}

/* A byte buffer. One zero byte always follows the data, so that a buffer
 * holding text can be given to a platform function as it is. */
typedef struct reex_bytes {
    reex_obj hdr;
    int32_t length;
    _Alignas(8) uint8_t data[];
} reex_bytes;

static const reex_class reexc_Bytes = { "Bytes", NULL, sizeof(reex_bytes), NULL, NULL };

static size_t reex_size(const reex_obj *o)
{
    return o->cls->size + (o->cls == &reexc_Bytes ? (size_t)((const reex_bytes *)o)->length + 1 : 0);
}

static reex_obj *reex_new_sized(const reex_class *cls, size_t size, const char *where)
{
    if (size > reex_limit || reex_used > reex_limit - size)
        reex_fatal("out of memory", where);
    reex_obj *o = calloc(1, size);
    if (!o)
        reex_fatal("out of memory", where);
    o->cls = cls;
    o->refs = 1;
    o->next = reex_live;
    if (reex_live)
        reex_live->prev = o;
    reex_live = o;
    reex_used += size;
    reex_count++;
    return o;
}

static reex_obj *reex_new(const reex_class *cls, const char *where)
{
    return reex_new_sized(cls, cls->size, where);
}

static inline reex_obj *reex_retain(reex_obj *o)
{
    if (o)
        o->refs++;
    return o;
}

static void reex_release(reex_obj *o)
{
    if (!o || --o->refs > 0)
        return;
    for (const reex_class *c = o->cls; c; c = c->parent)
        if (c->drop)
            c->drop(o);
    if (o->prev)
        o->prev->next = o->next;
    else
        reex_live = o->next;
    if (o->next)
        o->next->prev = o->prev;
    reex_used -= reex_size(o);
    reex_count--;
    free(o);
}

static inline reex_obj *reex_check(reex_obj *o, const char *where)
{
    if (!o)
        reex_fatal("call on an empty object field", where);
    return o;
}

static reex_obj *reex_bytes_create(int32_t size, const char *where)
{
    if (size < 0)
        reex_fatal("negative size", where);
    reex_obj *o = reex_new_sized(&reexc_Bytes, sizeof(reex_bytes) + (size_t)size + 1, where);
    ((reex_bytes *)o)->length = size;
    return o;
}

static reex_obj *reex_bytes_of(const char *text, const char *where)
{
    size_t n = strlen(text);
    if (n > INT32_MAX)
        reex_fatal("text too long", where);
    reex_obj *o = reex_bytes_create((int32_t)n, where);
    memcpy(((reex_bytes *)o)->data, text, n);
    return o;
}

static inline uint8_t *reex_bytes_data(reex_obj *o, const char *where)
{
    return ((reex_bytes *)reex_check(o, where))->data;
}

static inline int32_t reex_bytes_length(reex_obj *o, const char *where)
{
    return ((reex_bytes *)reex_check(o, where))->length;
}

static inline uint8_t *reex_bytes_at(reex_obj *o, int32_t at, const char *where)
{
    if (at < 0 || at >= reex_bytes_length(o, where))
        reex_fatal("position outside the buffer", where);
    return ((reex_bytes *)o)->data + at;
}

static inline int32_t reex_bytes_get(reex_obj *o, int32_t at, const char *where)
{
    return *reex_bytes_at(o, at, where);
}

static inline void reex_bytes_set(reex_obj *o, int32_t at, int32_t value, const char *where)
{
    *reex_bytes_at(o, at, where) = (uint8_t)value;
}

/* An int in the four bytes from a position, in the order that the processor keeps them. */
static inline uint8_t *reex_bytes_int_at(reex_obj *o, int32_t at, const char *where)
{
    if (at < 0 || at > reex_bytes_length(o, where) - 4)
        reex_fatal("position outside the buffer", where);
    return ((reex_bytes *)o)->data + at;
}

static inline int32_t reex_bytes_getInt(reex_obj *o, int32_t at, const char *where)
{
    int32_t value;
    memcpy(&value, reex_bytes_int_at(o, at, where), sizeof value);
    return value;
}

static inline void reex_bytes_setInt(reex_obj *o, int32_t at, int32_t value, const char *where)
{
    memcpy(reex_bytes_int_at(o, at, where), &value, sizeof value);
}

/* Copies a part of one buffer into another, or to another place in the same one. */
static inline void reex_bytes_setPart(reex_obj *o, int32_t at, reex_obj *source, int32_t from, int32_t size, const char *where)
{
    if (size < 0 || at < 0 || from < 0 || at > reex_bytes_length(o, where) - size || from > reex_bytes_length(source, where) - size)
        reex_fatal("position outside the buffer", where);
    memmove(((reex_bytes *)o)->data + at, ((reex_bytes *)source)->data + from, (size_t)size);
}

/* A list of objects. Their places are in a byte buffer, which is changed for a
 * larger one when it is full, so that all memory goes through reex_new_sized. */
typedef struct reex_list {
    reex_obj hdr;
    int32_t count;
    reex_obj *places; /* a reex_bytes; NULL until something is added */
} reex_list;

static inline reex_obj **reex_list_places(reex_obj *o)
{
    return (reex_obj **)(void *)((reex_bytes *)((reex_list *)o)->places)->data;
}

static void reex_list_drop(reex_obj *o)
{
    for (int32_t i = 0; i < ((reex_list *)o)->count; i++)
        reex_release(reex_list_places(o)[i]);
    reex_release(((reex_list *)o)->places);
}

static const reex_class reexc_List = { "List", NULL, sizeof(reex_list), reex_list_drop, NULL };

static reex_obj *reex_list_create(const char *where)
{
    return reex_new(&reexc_List, where);
}

static inline int32_t reex_list_count(reex_obj *o, const char *where)
{
    return ((reex_list *)reex_check(o, where))->count;
}

static void reex_list_add(reex_obj *o, reex_obj *item, const char *where)
{
    int32_t count = reex_list_count(o, where);
    reex_list *list = (reex_list *)o;
    int32_t room = list->places ? reex_bytes_length(list->places, where) / (int32_t)sizeof(reex_obj *) : 0;
    if (count == room) {
        if (room > INT32_MAX / 2 / (int32_t)sizeof(reex_obj *))
            reex_fatal("list too long", where);
        reex_obj *larger = reex_bytes_create((room ? room * 2 : 4) * (int32_t)sizeof(reex_obj *), where);
        if (count)
            memcpy(((reex_bytes *)larger)->data, reex_list_places(o), (size_t)count * sizeof(reex_obj *));
        reex_release(list->places);
        list->places = larger;
    }
    reex_list_places(o)[count] = reex_retain(item);
    list->count = count + 1;
}

/* What is at a place, with a reference of its own. */
static inline reex_obj *reex_list_at(reex_obj *o, int32_t at, const char *where)
{
    if (at < 0 || at >= reex_list_count(o, where))
        reex_fatal("position outside the list", where);
    return reex_retain(reex_list_places(o)[at]);
}

static inline int32_t reex_div(int32_t a, int32_t b, const char *where)
{
    if (b == 0)
        reex_fatal("division by zero", where);
    return a / b;
}

static inline int32_t reex_mod(int32_t a, int32_t b, const char *where)
{
    if (b == 0)
        reex_fatal("division by zero", where);
    return a % b;
}

/* Normal end of the program. Objects still alive here are kept alive by
 * each other (a reference cycle); they are logged and released. */
static void reex_exit(void)
{
    if (reex_count) {
        char msg[64];
        snprintf(msg, sizeof msg, "%zu objects in a reference cycle", reex_count);
        reex_log(msg, "program end");
    }
    reex_stop(0);
}

/* Ends the program at once with an exit code: platform("reex_end", 1). */
static int32_t reex_end(int32_t code)
{
    reex_stop(code);
    return 0;
}

static void reex_print_int(int32_t v) { printf("%d\n", (int)v); }
static void reex_print_float(double v) { printf("%g\n", v); }
static void reex_print_bool(bool v) { puts(v ? "true" : "false"); }
static void reex_print_string(const char *v) { puts(v); }
static void reex_print_obj(reex_obj *o) { printf("<%s>\n", o ? o->cls->name : "empty"); }

#endif
