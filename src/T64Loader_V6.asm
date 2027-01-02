; T64Loader V6 - based on Boris Schneider-Johne's loader and The Joker's V5
; acme -f plain -o T64Loader_V6.bin T64Loader_V6.asm
; Append the T64 directly, then use cartconv -t md -p. Stock C64 ROMs.
; See V6 notes for placement limits and C128 timing.
!ifndef DISK_FIRST { DISK_FIRST = 0 }
!ifndef DRIVE8_FALLBACK { DRIVE8_FALLBACK = DISK_FIRST }
RAMSTART        = $033c            ; the RAM part of the loader goes here
COMPILEFORBANK  = $00              ; change here for the loader to live in a different bank

; Assembler switches (V5 defaults)

ENABLEAUTOSTART = 1                ; compile for autostart
ENABLEDIRECTORY = 0                ; compile directory function
COLORRAMFIX     = 0                ; reroute all loads that are only for $d800 to $dbff to colorram
FLICKER         = 0                ; if you want slow border flicker (only every 8K so visible only in long loads)

LOAD_UNDER_0400 = 1                ; allow low loads only for trusted files
SECOND_ADDR     = 0                ; 0 = load address always from file
ZP_END_ADDRESS  = 1                ; write end-address after load to zeropage $ae/$af
SEI_AFTER_EXIT  = 0                ; Set interrupt-flag on exit
CLI_AFTER_EXIT  = 0                ; Clear interrupt-flag on exit
ALT_CRT_INIT    = 1                ; alternative cartridge init (1 = yes ; 0 = original)
C128_FAST       = 0                ; 1 = temporary 2 MHz on C128, disrupts VIC display

DIR = TAPESTART+$40
COUNT = TAPESTART+$22              ; allocated slots, including deleted entries
!if ZP_END_ADDRESS {
ptr = $ae                          ; becomes exclusive end on success
} else {
ptr = $c1                          ; tape scratch, leave $bb and $ae/$af alone
}
; The short reset path can reach the IEC bus while a 1541 is still resetting.
; Use normal KERNAL RAM initialization for disk-enabled cartridges.
quickInit = ALT_CRT_INIT & (1-DRIVE8_FALLBACK)
* = $8000
    !word COLDSTART,WARMSTART
    !byte $c3,$c2,$cd,$38,$30

!if quickInit {
VICINIT:
    !byte $00,$0b,$00,$00,$00,$00,$c8,$00   ; $d010-$d017
    !byte $15,$71,$f0,$00,$00,$00,$00,$00   ; $d018-$d01f
    !byte $00,$00,$01,$02,$03,$f4,$f0,$f1   ; $d020-$d027
    !byte $f2,$f3,$f4,$f5,$f6,$f7,$fc       ; $d028-$d02e
}
COLDSTART:
    sei
    cld
    ldx #$ff
    txs
!if quickInit {
    lda #8
    sta $d016
    lda #0
    tax
-   sta $02,x
    sta $0100,x
    sta $0200,x
    sta $0300,x
    dex
    bne -
    ldx #15
-   sta $d000,x
    dex
    bpl -
    ldx #$1e
-   lda VICINIT,x
    sta $d010,x        ; stop at $d02e
    dex
    bpl -
    jsr $ff84          ; IOINIT sets $00 and $01
    ldx #0
    ldy #$a0
    jsr $fd8c
    jsr $fd15
    jsr $e51b
    lda #3
    sta $9a
} else {
    stx $d016
    jsr $fda3
    jsr $fd50
    lda #$a0
    sta $0284
    jsr $fd15
    jsr $ff5b
    lda #$69
    sta $0316
}
    jsr $e453
    jsr $e3bf
    jsr COPYLOADER
!if ENABLEAUTOSTART {
    lda DIR
    beq basic
    lda DIR+$10
    cmp #$21
    bne basic
    ; Decode !HHHH, uppercase hexadecimal only
    ldx #0
    ldy #2
pair:
    jsr digit
    asl
    asl
    asl
    asl
    sta target,y
    jsr digit
    ora target,y
    sta target,y
    dey
    bne pair
    sty $b7
!if SECOND_ADDR {
    stx $b9          ; X=4 forces absolute autoload
}
    jmp launch
digit:
    inx
    lda DIR+$10,x
    sec
    sbc #$30
    bcc invalid
    cmp #10
    bcc valid
    sbc #7
    cmp #10
    bcc invalid
    cmp #16
    bcs invalid
valid:
    rts
invalid:
    pla
    pla
}
basic:
!if ENABLEDIRECTORY {
    lda #<banner
    ldy #>banner
    jsr $ab1e
    jmp bootBasic
banner:
    !text "T64CRT"
    !byte 13,0
} else {
    jmp bootBasic
}

WARMSTART:
COPYLOADER:
    php
    sei
    ldy #endRam-RAMSTART   ; exclusive end, name buffer needs no copy
-   lda image-1,y
    sta RAMSTART-1,y
    dey
    bne -
    lda #<entry
    sta $0330
    lda #>entry
    sta $0331
!if DRIVE8_FALLBACK = 0 {
    lda #<save
    sta $0332
    lda #>save
    sta $0333
}
    plp
    rts


; Walk only the first ROM window. Skip unused entries, retain prefix matching.
search:
    ldx COUNT
!if DISK_FIRST {
    bne +
    jmp failed
+
} else {
    beq miss
}
    cpx #(($a000-DIR)/32)+1
    bcs miss
    lda COUNT+1
    bne miss
    lda #<DIR
    sta ptr
    lda #>DIR
    sta ptr+1
!if ENABLEDIRECTORY {
    lda #7
    sta $93
}
check:
    ldy #0
    lda (ptr),y
    beq next
    lda $b7
    beq found
    ldy names
!if ENABLEDIRECTORY {
    cpy #$24
    beq row
}
    cpy #$2a
    bne compare
    cmp #1
    beq found
compare:
    clc
    adc #15
    tay
-   lda (ptr),y
    cmp names-16,y
    bne next
    dey
    cpy #16
    bcs -
!if DISK_FIRST {
    jmp namedMatch
} else {
    bcc found
}
!if ENABLEDIRECTORY {
row:
    ldy #16
-   lda (ptr),y
    cmp #$a0
    bcs +
    cmp #$80
    bcs space
    cmp #32
    bcs +
space:
    lda #32
+   jsr $ffd2          ; stock screen CHROUT preserves X and Y
    iny
    cpy #32
    bne -
    lda #13
    jsr $ffd2
    dec $93
    beq listed
}
next:
    lda ptr
    clc
    adc #32
    sta ptr
    bcc +
    inc ptr+1
+   dex
    bne check
!if ENABLEDIRECTORY {
    lda $b7
    beq miss
    lda names
    cmp #$24
    beq listed
}
!if DRIVE8_FALLBACK {
    ; Only an exhausted search delegates. A bad entry or unsafe load fails.
    jmp diskLoad
}
miss:
    jmp failed
!if ENABLEDIRECTORY {
listed:
    lda #0
    sta $93
    ldx $2d
    ldy $2e
    jmp success
}
found:
    ldy #2
    lda (ptr),y
    sta startY+1
    iny
    lda (ptr),y
    sta dest+2
    iny
    lda (ptr),y
    sta endLo+1
    iny
    lda (ptr),y
    sta endHi+1

    ; Compute length. An end word of zero may represent $10000.
    sec
    lda endLo+1
    sbc startY+1
    tax
    lda endHi+1
    sbc dest+2
    tay
    bcs +
    lda endHi+1
    ora endLo+1
    bne miss
+   tya
    bne +
    txa
    beq miss
+
!if SECOND_ADDR {
    lda $b9
    bne absolute
    txa
    clc
    adc $c3
    sta endLo+1
    tya
    adc $c4
    sta endHi+1
    bcc +
    ora endLo+1
    bne miss
+   lda $c3
    sta startY+1
    lda $c4
    sta dest+2
}
absolute:
!if LOAD_UNDER_0400 = 0 {
    lda dest+2
    cmp #4
    bcc miss
}
!if COLORRAMFIX {
    ldx #$33
    lda dest+2
    cmp #$d8
    bcc normal
    cmp #$dc
    bcs normal
    lda endLo+1
    cmp #1
    lda endHi+1
    adc #0             ; round exclusive end up to next page
    beq normal
    cmp #$dd
    bcs normal
    ldx #$37
normal:
    stx mapping+1      ; reset on every file
}
    ; Add the page-aligned stub to the T64 offset, retaining bit 16.
    ldy #8
    lda (ptr),y
    sta source+1
    iny
    lda (ptr),y
    clc
    adc #>(TAPESTART-$8000)
    pha
    ror
    lsr
    lsr
    lsr
    lsr
    sta names          ; filename no longer needed
    pla
    and #31
    ora #$80
    sta source+2
    iny
    lda (ptr),y
    cmp #16
    bcs badBank
    asl
    asl
    asl
    adc names
!if COMPILEFORBANK {
    adc #COMPILEFORBANK       ; physical base, prior sum <=128
}
    tax
    bmi badBank
    iny
    lda (ptr),y
    bne badBank
    sta $93            ; report LOAD, not VERIFY
    jmp moveData
badBank:
    jmp failed

image:
!pseudopc RAMSTART {
!if ENABLEAUTOSTART {
launch:
    tya                ; Y=0 after parsing, A=0 requests LOAD
    jsr entry
    bcs bootBasic      ; never jump into a failed load
target:
    jmp $ffff
} else {
!if DRIVE8_FALLBACK { !fill 9,0 } ; keep room for the filename
}
bootBasic:
    jsr off
    cli
    jmp $e39a
entry:
    php
    sei
    cld
    tax
    bne reject         ; unsupported VERIFY must never overwrite memory
    ldy $b7
    beq mapped
    cpy #17
!if DRIVE8_FALLBACK {
    bcs longName
} else {
    bcs reject
}
-   dey
    lda ($bb),y
    sta names,y
    tya
    bne -
mapped:
    sty $90            ; clear KERNAL status
    lda $01
    pha                ; keep $ba intact
    lda #$37
    sta $01
!if COMPILEFORBANK {
    ldx #COMPILEFORBANK
}
    stx $de00        ; X still zero from LOAD for bank 0
    jmp search
!if DRIVE8_FALLBACK {
diskLoad:
    jsr off
    pla
    sta $01
longName:
    plp
    lda #0
    jmp $f4a5                 ; KERNAL already saved X/Y at $c3/$c4
}
    ; The speed byte is present only after entering the copy loop.
bankOverflow:
!if C128_FAST {
    pla
    sta $d030
}
failed:
    jsr off
    pla
    sta $01
reject:
    plp
!if CLI_AFTER_EXIT {
    cli
} else {
    !if SEI_AFTER_EXIT { sei }
}
    lda #4
    sec
    rts

moveData:
!if C128_FAST {
    ; I/O visible here. Leave the clock alone during directory search.
    lda $d030
    pha
    ora #1
    sta $d030
}
startY:
    ldy #0
selectBank:
    stx $de00
mapping:
    lda #$33
    sta $01
source:
    lda $8000
dest:
    sta $0800,y        ; only the high operand changes, Y is the low byte
    iny
    bne endLo
    inc dest+2
endLo:
    cpy #0
    bne advance
    lda dest+2
endHi:
    cmp #0
    beq done
advance:
    inc source+1
    bne source
    inc source+2
    lda source+2
    cmp #$a0
    bne source
    lda #$37
    sta $01
!if FLICKER {
    inc $d020
}
    inx
    bmi bankOverflow   ; never treat bank $80 as data
    lda #$80
    sta source+2
    bne selectBank
done:
!if ZP_END_ADDRESS {
    sty $ae
    sta $af
}
    ldx endLo+1
    tay
    lda #$37
    sta $01
!if C128_FAST {
    pla
    sta $d030
}
success:
    jsr off
    pla
    sta $01
    plp
!if CLI_AFTER_EXIT {
    cli
} else {
    !if SEI_AFTER_EXIT { sei }
}
save:                  ; a SAVE call has no LOAD stack frame
    clc
    rts
off:
    lda #$80
    sta $de00
    rts
endRam:
!if DRIVE8_FALLBACK {
    ; Once boot completes the launch and BASIC stubs are dead. The initial
    ; nameless autoload writes only names[0], the already executed TYA.
    names = RAMSTART
    !if entry < names+16 { !error "Need 16 reusable boot bytes" }
} else {
    names = endRam
}
}
rawEnd:
!if COMPILEFORBANK > 127 { !error "Magic Desk bank must be 0..127" }
!if COMPILEFORBANK < 0 { !error "Negative bank" }
!if endRam-RAMSTART > 255 { !error "Installer exceeds 255 bytes" }
!if RAMSTART >= $033c {
    !if RAMSTART < $0400 {
        !if endRam > $0400 { !error "Resident overflow" }
        !if names+16 > $0400 { !error "Cassette buffer overflow" }
    }
}
!if DISK_FIRST {
namedMatch:
    lda COUNT
    sec
    stx $93
    sbc $93
    tax
    inx
    ldy $b7
    jsr preferDisk
    bcs +
    jmp found
+   jmp diskLoad
}
!if DISK_FIRST {
nameBase = 16
    !source "diskfirst.asm"
    !fill 8,0
} else {
!if rawEnd > $8300 { !error "Stub exceeds 768 bytes" }
!align 255,0,0
}
TAPESTART:
