// Stand-in for the camera's libsencore.so, ONLY to link the write levels on the PC (never run): same soname and the same dynamic symbols,
// in the order the real library gives them to the linker (the three imports of readcheck.c and _end/_edata/__bss_start).
	.text
	.globl _Z8dmm_freej
	.type _Z8dmm_freej, %function
_Z8dmm_freej: ret
	.data
	.globl _end
_end: .byte 0
	.globl _edata
_edata: .byte 0
	.text
	.globl _Z9dmm_allocjPj
	.type _Z9dmm_allocjPj, %function
_Z9dmm_allocjPj: ret
	.data
	.globl __bss_start
__bss_start: .byte 0
	.text
	.globl sen_dma_transfer
	.type sen_dma_transfer, %function
sen_dma_transfer: ret
