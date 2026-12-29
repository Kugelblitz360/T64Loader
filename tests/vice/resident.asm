; Use every byte formerly reserved by the prototype as application memory.
; No writes to this program image. The monitor compares it after all calls.
*=$c000
    sei
    cld
    ldx #38
    lda #$a5
-   sta $03d9,x
    dex
    bpl -
    ; SETNAM points to RAM hidden when ROM bank zero is selected.
    ldx #4
-   lda name,x
    sta $8000,x
    dex
    bpl -
    lda #0
    sta $3000
    sta $3001
    sta $3002
    sta $3003
    sta $3004
    sta $3005
    sta $3006
    sta $3007
    sta $3008
    sta $3009
    sta $300a
    sta $300b
    ; Ten independent handles on one sequential file.
openNext:
    lda #5
    ldx #0
    ldy #$80
    jsr $ffbd
    lda $98
    tay
    clc
    adc #1
    ldx #8
    jsr $ffba
    jsr $ffc0
    bcc +
    jmp done
+   lda $98
    cmp #10
    bne openNext
    sta $3000
    ; Read N bytes on LFN N, leaving ten distinct cursors.
    lda #1
    sta $3010
select:
    ldx $3010
    jsr $ffc6
    ldx $3010
-   jsr $ffcf
    dex
    bne -
    jsr $ffcc
    inc $3010
    lda $3010
    cmp #11
    bne select
    ; Remove LFN 4 while LFN 10 is selected. Stock tables swap 10 into 4.
    ldx #10
    jsr $ffc6
    lda #4
    jsr $ffc3
    jsr $ffcf
    sta $3001
    jsr $ffcc
    ldx #10
    jsr $ffc6
    jsr $ffcf
    sta $3002
    jsr $ffcc
    ldx #5
    jsr $ffc6
    jsr $ffcf
    sta $3003
    jsr $ffcc
    ; A LOAD during an open stream must not clobber any file position.
    lda #4
    ldx #<part
    ldy #>part
    jsr $ffbd
    lda #12
    ldx #8
    ldy #1
    jsr $ffba
    lda #0
    jsr $ffd5
    bcs done
    stx $3004
    sty $3005
    ldx #5
    jsr $ffc6
    jsr $ffcf
    sta $3006
    jsr $ffcc
    jsr $ffe7
    lda $98
    sta $3007
    lda #$5a
    sta $3008
done:
    ; The last 17 bytes of PART are beneath BASIC ROM. Expose that RAM
    ; for the monitor only after all KERNAL operations have completed.
    lda #$36
    sta $01
    jmp $c7f0
name: !text "BYTES"
part: !text "PART"
!fill $c7f0-*, $a9
    jmp $c7f0
!fill $c800-*, $5a
