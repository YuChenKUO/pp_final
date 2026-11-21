bin/cwsa: src/cwsa.cu
	mkdir -p bin
	nvcc -O3 -std=c++17 -gencode arch=compute_86,code=sm_86 -gencode arch=compute_89,code=sm_89 -o $@ $<

clean:
	rm -f bin/cwsa bin/cwsa_cpu code.txt

# CPU port of cwsa (same options, host threads instead of a GPU): the baseline for the GPU speed-up
bin/cwsa_cpu: src/cwsa_cpu.cpp
	mkdir -p bin
	g++ -O3 -std=c++17 -mpopcnt -pthread -o $@ $<
