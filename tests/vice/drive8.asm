*=$2000
    cli
    lda #0                   ; test runner patches the MDX flag
    sta $2ff0
    lda #0
    sta $3000
    sta $3001
    sta $3002
    sta $3003
    sta $3004
    ; Before any disk save, the selected file must come from ROM.
    lda #5
    ldx #<saveName
    ldy #>saveName
    jsr $ffbd
    jsr load
    lda $3100
    sta $3006
    lda $2ff0
    beq +
    jsr readScore
    sta $3007
+   lda #$42
    sta $3100
    lda #$43
    sta $3101
    lda #0
    sta $02
    lda #$31
    sta $03
    lda #1
    ldx #8
    ldy #1
    jsr $ffba
    lda #5
    ldx #<saveName
    ldy #>saveName
    jsr $ffbd
    lda #2
    ldx #2
    ldy #$31
    jsr $ffd8
    bcs fail1
    inc $3000
    lda #0
    sta $3100
    jsr load
    bcs fail1
    lda $3100
    sta $3001
    inc $3000
    lda #3
    ldx #<hit
    ldy #>hit
    jsr $ffbd
    jsr load
    bcs fail1
    lda $3100
    sta $3002
    inc $3000
    jmp streams
fail1:
    jmp done
load:
    lda #1
    ldx #8
    ldy #1
    jsr $ffba
    lda #0
    jmp $ffd5
streams:
    lda #2
    ldx #8
    ldy #2
    jsr $ffba
    lda #9
    ldx #<writeName
    ldy #>writeName
    jsr $ffbd
    jsr $ffc0
    bcs fail1
    ldx #2
    jsr $ffc9
    bcs fail1
    lda #$51
    jsr $ffd2
    lda #$52
    jsr $ffd2
    jsr $ffcc
    lda #2
    jsr $ffc3
    ; Append via an explicit write mode, even though SCORE is on the cart.
    lda #2
    ldx #8
    ldy #2
    jsr $ffba
    lda #9
    ldx #<appendName
    ldy #>appendName
    jsr $ffbd
    jsr $ffc0
    bcs fail1
    ldx #2
    jsr $ffc9
    bcs fail1
    lda #$53
    jsr $ffd2
    jsr $ffcc
    lda #2
    jsr $ffc3
    inc $3000
    lda #3
    ldx #8
    ldy #3
    jsr $ffba
    lda #9
    ldx #<readName
    ldy #>readName
    jsr $ffbd
    jsr $ffc0
    bcs done
    lda #4
    ldx #8
    ldy #4
    jsr $ffba
    lda #3
    ldx #<hit
    ldy #>hit
    jsr $ffbd
    jsr $ffc0
    bcs done
    ldx #3
    jsr $ffc6
    bcs done
    jsr $ffcf
    jsr $ffcf
    jsr $ffcf
    sta $3003
    jsr $ffcc
    lda #3
    jsr $ffc3
    ldx #4
    jsr $ffc6
    bcs done
    jsr $ffcf
    jsr $ffcf
    jsr $ffcf
    sta $3004
    jsr $ffcc
    lda #4
    jsr $ffc3
    lda $2ff0
    beq +
    jsr readScore
    sta $3008
+   inc $3000
    lda #7
    ldx #<absent
    ldy #>absent
    jsr $ffbd
    jsr load
    bcc done
    sta $3005
done:
    jmp $4000
saveName: !text "SAVED"
hit: !text "HIT"
writeName: !text "SCORE,S,W"
readName: !text "SAVED,P,R"
appendName: !text "SCORE,S,A"
absent: !text "MISSING"

readScore:
    lda #5
    ldx #8
    ldy #5
    jsr $ffba
    lda #11
    ldx #<scoreRead
    ldy #>scoreRead
    jsr $ffbd
    jsr $ffc0
    bcs +
    ldx #5
    jsr $ffc6
    jsr $ffcf
    pha
    jsr $ffcc
    lda #5
    jsr $ffc3
    pla
+   rts
scoreRead: !text "0:SCORE,S,R"
