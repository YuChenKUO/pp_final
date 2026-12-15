NVCC ?= $(if $(wildcard /usr/local/cuda/bin/nvcc),/usr/local/cuda/bin/nvcc,nvcc)
GENCODE ?= -gencode arch=compute_86,code=sm_86 -gencode arch=compute_89,code=sm_89

bin/cwsa: src/cwsa.cu src/code_io.h src/dcore.h src/work_budget.h
	mkdir -p bin
	$(NVCC) -O3 -std=c++17 $(GENCODE) -o $@ $<

clean:
	rm -f bin/cwsa bin/cwsa_cpu bin/echols_seed code.txt

# CPU port of cwsa (same options, host threads instead of a GPU): the baseline for the GPU speed-up
bin/cwsa_cpu: src/cwsa_cpu.cpp src/code_io.h src/dcore.h src/work_budget.h
	mkdir -p bin
	g++ -O3 -std=c++17 -mpopcnt -pthread -o $@ $<

# Keep upstream sources unchanged; pass the benchmark's distance to its direct-seed solver.
ECHOLS_ROOT := third_party/cwc-seeded-tabu-search
ECHOLS_LIB := $(filter-out $(ECHOLS_ROOT)/src/main.c,$(wildcard $(ECHOLS_ROOT)/src/*.c))
bin/echols_seed: benchmarks/echols/seed_driver.c $(ECHOLS_LIB) $(wildcard $(ECHOLS_ROOT)/include/*.h)
	mkdir -p bin
	$(CC) -Wall -Wextra -std=c11 -O3 -march=native -mtune=native -fomit-frame-pointer -flto -I$(ECHOLS_ROOT)/include -o $@ $< $(ECHOLS_LIB) -flto
