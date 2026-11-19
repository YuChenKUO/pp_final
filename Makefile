bin/cwsa: src/cwsa.cu
	mkdir -p bin
	nvcc -O3 -std=c++17 -gencode arch=compute_86,code=sm_86 -gencode arch=compute_89,code=sm_89 -o $@ $<

clean:
	rm -f bin/cwsa code.txt
