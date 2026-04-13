/*
 * benchmark_matrix_ids.h — canonical IDs for gem5/benchmark_matrix_gem5.c
 * and scripts/run_benchmark_matrix.py (must stay in sync).
 */
#ifndef BENCHMARK_MATRIX_IDS_H
#define BENCHMARK_MATRIX_IDS_H

/* A. Instruction-level isolation & SCRD polling (poll = SCDOTs per SCRD) */
#define B_MICRO_SCGEN        0
#define B_MICRO_SCDOT        1
#define B_MICRO_SCACC        2
#define B_MICRO_SCRD_POLL_1  3
#define B_MICRO_SCRD_POLL_2  4
#define B_MICRO_SCRD_POLL_4  5
#define B_MICRO_SCRD_POLL_8  6
#define B_MICRO_SCRD_POLL_16 7

/* B. Kernel-level */
#define B_DOT_16             8
#define B_DOT_64             9
#define B_DOT_256            10
#define B_DOT_1024           11
#define B_FIR_8              12
#define B_FIR_16             13
#define B_FIR_32             14
#define B_SIGMOID            15
#define B_MATVEC_16          16

/* C. AI-level */
#define B_FC_64              17
#define B_FC_128             18
#define B_CONV_3x3_8         19
#define B_CONV_3x3_16        20
#define B_CNN_MAC_CHAIN        21
#define B_TINY_MLP           22
#define B_TINY_CNN           23

#define B_MATRIX_NUM         24

#endif
