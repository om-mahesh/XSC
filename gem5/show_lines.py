lines = open('/mnt/c/Users/omdag/OneDrive/Desktop/fuzzy_risc_v/src/arch/riscv/isa/decoder.isa').readlines()
for i in range(6326, 6342):
    print(f'{i+1}: {lines[i]}', end='')
