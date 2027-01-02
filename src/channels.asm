; T64Loader experimental ROM-resident device 8, stock C64 KERNAL
; Assemble directly with ACME. Append a page-aligned MDX directory with t64cart.py.
; All private resident code and data live in the cassette buffer.
!ifndef C128_FAST { C128_FAST = 0 } ; ACME -DC128_FAST=1 for accelerated LOAD
!ifndef DISK_FIRST { DISK_FIRST = 0 }
!ifndef DRIVE8_FALLBACK { DRIVE8_FALLBACK = DISK_FIRST }
; The stock file table also holds real device 8 files in hybrid mode.
; Use a private device marker for ROM streams and selected I/O.
!if DRIVE8_FALLBACK {
    cartDevice = $80
} else {
    cartDevice = 8
}
!ifndef MAX_CHANNELS { MAX_CHANNELS = 10 }
!if MAX_CHANNELS < 1 { !error "Need at least one channel" }
!if MAX_CHANNELS > 10 { !error "KERNAL supports ten channels" }
!ifndef COMPILEFORBANK { COMPILEFORBANK = 0 }
!ifndef COLORRAMFIX { COLORRAMFIX = 0 }
!ifndef FLICKER { FLICKER = 0 }
!ifndef SECOND_ADDR { SECOND_ADDR = 0 }
!ifndef ENABLEDIRECTORY { ENABLEDIRECTORY = 1 }
!if COMPILEFORBANK < 0 { !error "Negative bank" }
!if COMPILEFORBANK > 127 { !error "Invalid bank" }
lat=$0259
fat=$0263
sat=$026d
nopen=$98
ptr=$ae
COUNT=directory           ; first unused slot, slot zero describes LOAD "$"
launchPC=directory+1
kind=16                   ; initial cursor low byte ($fe = PRG, 0 = stream)
recordSize=17
startAddr=18
byteCount=20
sourceBank=22
sourcePage=23
*=$8000
    !word cold,install
    !byte $c3,$c2,$cd,$38,$30

; Every bank starts with this page. Never fetch bank-specific instructions
; until the home-bank selection is complete and I/O is visible again.
copy:
    lda bank
selectBank:
    sta $de00
!if COLORRAMFIX {
    lda tempL
} else {
    lda #$33
}
    sta $01
nextPage:
    cpx #0
    beq partial
block:
!for i,1,4 {
    lda (ptr),y
    sta ($ac),y
    iny
}
    bne block
    dex
    bne advance
    lda sizeL
    beq copied
advance:
    inc $ad
    inc ptr+1
    lda ptr+1
    cmp #$a0
    bne nextPage
    lda #$81
    sta ptr+1
    lda #$37
    sta $01
!if FLICKER { inc $d020 }
    inc bank
    lda bank
    bpl selectBank
    bcs home ; CMP #$a0 set carry
partial:
    lda (ptr),y
    sta ($ac),y
    iny
    cpy sizeL
    bne partial
copied:
    clc
home:
    lda #$37
    sta $01
    lda #COMPILEFORBANK
    sta $de00
    rts

fetchData:
    ldy #0
    pla
    sta $de00
    lda (ptr),y
    clc
    rts
enter:
    cld
    stx savedX
    sty savedY
    ; Remove the JSR address below port, A and P. Preserve P and port for leave.
    pla
    sta portTmp
    pla
    sta savedA+1
    pla
    tay
    pla
    tax
    pla
    tya
    pha
    lda portTmp
    pha
    jsr savePtr
    jsr invoke
finish:
    sta savedA+1
    lda #$18
    bcc +
    lda #$38
+   sta action
    lda #$60
    sta action+1
restore:
    lda oldL
    sta ptr
    lda oldH
    sta ptr+1
    ldy savedY
    lda savedX
    pha
    ldx #workEnd-gate-1
-   lda image,x
    sta gate,x
    dex
    bpl -
    pla
    tax
    lda #$80
    jmp leave

; Each stub's JSR return low byte selects its corresponding ROM handler.
; The high byte is discarded. All stubs must be on the same page.
!ifndef RAMSTART { RAMSTART = $033c }
vOpen=RAMSTART
!if (<vOpen) > 226 { !error "Stub return addresses must share a page" }
vClose=vOpen+3
vInput=vClose+3
vOutput=vInput+3
vClear=vOutput+3
vRead=vClear+3
vWrite=vRead+3
vGet=vWrite+3
vAll=vGet+3
vLoad=vAll+3
seed: jsr gate
image:
!pseudopc vLoad+3 {
gate:
    php
    sei
    pha
    lda $01
    pha
    lda #$37
    sta $01
    lda #COMPILEFORBANK
    sta $de00
    jmp enter
leave:
    sta $de00
    pla
    sta $01
    plp
savedA: lda #0
action:
    clc                        ; CLC/SEC + RTS, or JMP to stock service
    rts
    nop
vSave:
    clc
    rts

; Fetch from the caller's address space, including RAM hidden by bank 0.
readHidden:
    sta $de00
    lda ($bb),y
    stx $de00                  ; X=home bank
    rts
codeEnd:
; No nested calls. While ROM is active the entry gate doubles as scratch.
; Restore it from the mirrored ROM image before unmapping any bank.
savedX = gate
savedY = gate+1
oldL = gate+2
oldH = gate+3
tempL = gate+4
tempH = gate+5
sizeL = gate+6
sizeH = gate+7
rec = gate+8
bank = gate+9
offset = gate+10
nameLen = gate+11
first = gate+12
oldClock = first
portTmp = first
workEnd = gate+13
!if workEnd > leave { !error "Gate scratch overflow" }

inIndex = codeEnd
cmdLen = inIndex+1
cmd = cmdLen+1
statusPos = cmd+6
curPage = statusPos+1
curBank = curPage+1
leftL = curBank+1
leftH = leftL+1
header = leftH+1
slot = header+1
posL = slot+MAX_CHANNELS
posH = posL+MAX_CHANNELS
remain = posH+MAX_CHANNELS
ramEnd = remain+MAX_CHANNELS
}
!if ramEnd != RAMSTART+85+4*MAX_CHANNELS { !error "Unexpected resident size" }

!if image+workEnd-gate > $8100 { !error "Mirror overflow" }
; The rest of the install image may cross the page boundary.
cold:
    sei
    cld
    ldx #$ff
    txs
    stx $d016
    jsr $fda3
    jsr $fd50
    lda #$a0
    sta $0284
    jsr $fd15
    jsr $ff5b
    lda #$69
    sta $0316
    jsr $e453
    jsr $e3bf
    jsr install
    jsr savePtr
    lda launchPC+1
    beq basic
    sta action+2
    lda launchPC
    sta action+1
    lda #0
    sta $b7
!if SECOND_ADDR {
    ldx #1
    stx $b9
}
    sta savedA+1
    jsr load
    bcs basic
    php
    jmp startProgram
basic:
    lda #<$e39a
    sta action+1
    lda #>$e39a
    sta action+2
    lda #$20
    pha                       ; BASIC starts with interrupts enabled
startProgram:
    lda $01
    pha
    jmp tail

savePtr:
    lda ptr
    sta oldL
    lda ptr+1
    sta oldH
    rts
install:
    php
    sei
    lda #0
    ldy #ramEnd-codeEnd
-   sta codeEnd-1,y
    dey
    bne -
    ldy #codeEnd-vLoad
-   lda seed-1,y
    sta vLoad-1,y
    dey
    bne -
    ; Propagate the final JSR backwards, three bytes at a time.
    ldy #vLoad-vOpen
-   lda vOpen+2,y
    sta vOpen-1,y
    dey
    bne -
    ldx #25
-   lda vectors,x
    sta $031a,x
    dex
    bpl -
    plp
    rts
vectors:
    !word vOpen,vClose,vInput,vOutput,vClear,vRead,vWrite,$f6ed,vGet,vAll
!if DRIVE8_FALLBACK {
    !word $fe66,vLoad,$f5ed     ; stock SAVE, no cartridge mapping
} else {
    !word $fe66,vLoad,vSave
}

; X is an offset in steps of three, so the handler table has a pad byte.
handlers:
    !word chOpen-1
    !byte 0
    !word chClose-1
    !byte 0
    !word chInput-1
    !byte 0
    !word chOutput-1
    !byte 0
    !word chClear-1
    !byte 0
    !word chRead-1
    !byte 0
    !word chWrite-1
    !byte 0
    !word chGet-1
    !byte 0
    !word chAll-1
    !byte 0
    !word load-1
invoke:
    lda handlers+1-(<(vOpen+2)),x
    pha
    lda handlers-(<(vOpen+2)),x
    pha
    ldx savedX
    lda savedA+1
    rts
; Tail calls must run after unmapping the cartridge. Discard invoke's return.
foreign:
    stx action+1
    sty action+2
    pla
    pla
tail:
    lda #$4c
    sta action
    jmp restore

; Only cartDevice selects a resident stream. Leave real IEC I/O to the KERNAL.
chOpen:
    lda $ba
    cmp #8
    beq +
diskOpen:
    ldx #<$f34a
    ldy #>$f34a
    jmp foreign
+   lda $b8
    jsr findLF
    bcs +
already:
    lda #2
    sec
    rts
!if DRIVE8_FALLBACK {
+   lda $b9
    cmp #1                    ; implicit device 8 write
    beq diskOpen
    and #15
    cmp #15
    bne chFile                ; only reserve a local SA after lookup
} else {
+   ldx nopen
    cpx #MAX_CHANNELS
    bcc +
    lda #1
    sec
    rts
+   lda $b9
}
    jsr findSA
    bcc already
    cmp #$6f             ; failed findSA leaves normalized SA in A
    bne chFile
!if DRIVE8_FALLBACK {
    ; A command channel belongs to the disk unless a cartridge REL is open.
    ; Explicit DOS commands other than binary P go to the disk.
    lda $b7
    beq relCheck
    ldy #0
    ldx #0
    jsr getName
    cmp #$50
    bne diskOpen
relCheck:
    ldx nopen
-   dex
    bmi diskOpen
    lda fat,x
    cmp #cartDevice
    bne -
    lda sat,x
    cmp #$6f
    beq -
    jsr meta
    lda rec
    beq -
    jsr checkRoom
    bcs tooMany
}
    lda $b7
    beq register
    cmp #7
    bcs badCommand
    sta cmdLen
    ldy #0
    ldx #0
-   jsr getName
    sta cmd,y
    iny
    cpy cmdLen
    bcc -
    jsr execute
    beq register
badCommand:
    jsr syntax
    beq register
!if DRIVE8_FALLBACK {
checkRoom:
    ldx nopen
    cpx #MAX_CHANNELS
    rts
tooMany:
    lda #1
    sec
    rts
}
chFile:
    jsr lookup
!if DRIVE8_FALLBACK {
    bcc +
    jmp diskOpen
+   lda $b9
    jsr findSA
    bcs +
    jmp already
+   jsr checkRoom
    bcs tooMany
} else {
    bcc +
    lda #4
    sec
    rts
+   ldx nopen
}
    lda offset
    sta slot,x
    ldy #recordSize
    lda (ptr),y
    sta remain,x
    dey
    lda (ptr),y
    sta posL,x
    beq +
    lda #$ff                 ; -2 and -1 are PRG address bytes
+   sta posH,x
    jsr okStatus
register:
    ldx nopen
    lda $b8
    sta lat,x
    lda #cartDevice
    sta fat,x
    lda $b9
    and #15
    ora #$60
    sta sat,x
    inc nopen
    jmp channelReady

findSA:
    and #15
    ora #$60
    ldx nopen
-   dex
    bmi noLF
    cmp sat,x
    bne -
    ldy fat,x
    cpy #cartDevice
    bne -
    clc
    rts
findLF:
    ldx nopen
-   dex
    bmi noLF
    cmp lat,x
    bne -
    clc
    rts
noLF:
    sec
    rts
findCart:
    txa
    jsr findLF
    bcs noLF
    lda fat,x
    cmp #cartDevice
    bne noLF
    lda sat,x
    and #15
    clc
    rts
chClose:
    jsr findLF
    bcs stockClose
    lda fat,x
    cmp #cartDevice
    beq localClose
    ; A stock CLOSE moves the last file into the vacated table entry too.
    ldy nopen
    dey
    jsr moveState
stockClose:
    ldx #<$f291
    ldy #>$f291
    jmp foreign
localClose:
    lda sat,x
    cmp #$6f
    bne +
    txa
    pha
    jsr clearOut
    pla
    tax
+   cpx inIndex
    bne +
    jsr clearIn
+   dec nopen
    ldy nopen
    lda lat,y
    sta lat,x
    lda fat,y
    sta fat,x
    lda sat,y
    sta sat,x
moveState:
    cpy #MAX_CHANNELS
    bcs closed
    cpy inIndex
    bne +
    stx inIndex
+   lda slot,y
    sta slot,x
    lda posL,y
    sta posL,x
    lda posH,y
    sta posH,x
    lda remain,y
    sta remain,x
closed:
    clc
    rts
chInput:
    jsr findCart
    bcc +
    ldx #<$f20e
    ldy #>$f20e
    jmp foreign
+   stx inIndex
    cmp #15
    beq +
    jsr prime
+   lda #cartDevice
    sta $99
    bne channelReady
chOutput:
    jsr findCart
    bcc +
    ldx #<$f250
    ldy #>$f250
    jmp foreign
+   cmp #15
    beq +
    jsr protect
    lda #7
    sec
    rts
+   lda #cartDevice
    sta $9a
    lda #0
    sta cmdLen
channelReady:
    lda #0
    sta $90
    clc
    rts
chAll:
    lda #0
    sta nopen
chClear:
    jsr clearIn
    jsr clearOut
    ldx #<$f333
    ldy #>$f333
    jmp foreign
clearIn:
    lda $99
    cmp #cartDevice
    bne +
    lda #0
    sta $99
+   rts
clearOut:
    lda $9a
    cmp #cartDevice
    bne +
    lda #3
    sta $9a
    lda cmdLen
    beq +
    jsr execute
+   rts

; Cartridge-off reads avoid reserving a 16-byte name buffer and allow names
; under $8000-$9fff. OPEN compares padded names. LOAD keeps V6 prefix matching.
getName:
    lda #$80
!if COMPILEFORBANK {
    ldx #COMPILEFORBANK
    jsr readHidden
    ldx #0
    rts
} else {
    jmp readHidden
}
lookup:
    ldx #0
    ldy #0
    lda $b7
    beq notName
    jsr getName
    cmp #$30
    bne parseName
    iny
    cpy $b7
    beq noPrefix
    jsr getName
    cmp #$3a
    bne noPrefix
    iny
    bne parseName
noPrefix:
    dey
parseName:
    sty first
-   cpy $b7
    beq nameDone
    jsr getName
    cmp #$2c
    beq suffixStart
    iny
    bne -
suffixStart:
    sty nameLen
suffix:
    iny
    cpy $b7
    beq parsed
    jsr getName
    cmp #$57
    beq writeDenied
    cmp #$41
    beq writeDenied
    cmp #$4c
    beq parsed
    cmp #$50
    beq suffix
    cmp #$53
    beq suffix
    cmp #$52
    beq suffix
    cmp #$2c
    beq suffix
notName:
!if DRIVE8_FALLBACK = 0 { jsr missing }
    sec
    rts
writeDenied:
!if DRIVE8_FALLBACK = 0 { jsr protect }
    sec
    rts
nameDone:
    sty nameLen
parsed:
    lda nameLen
    sec
    sbc first
    beq notName
    sta nameLen
    lda #1
    bne scan
loadName:
    ldx #0
    stx first
    lda $b7
    sta nameLen
    txa
scan:
    sta rec                  ; 0 LOAD, 1 OPEN
    lda nameLen
    cmp #17
    bcs notName
    cmp #1
    bne normalScan
    ldy first
    jsr getName
!if ENABLEDIRECTORY {
    cmp #$24
    bne +
    stx offset
    jmp point
+
}
    cmp #$2a
    bne normalScan
    stx nameLen
normalScan:
    lda #1
    sta offset
scanEntry:
    lda offset
    cmp COUNT
    bcs notName
    jsr point
    lda rec
    bne checkName
    ldy #kind
    lda (ptr),y
    beq nextSlot
checkName:
    lda nameLen
    beq matched
    stx tempL
compare:
    lda tempL
    cmp nameLen
    bcs padding
    adc first            ; CMP above left carry clear
    tay
    jsr getName
    jmp compareByte
padding:
    lda rec
    beq matched
    lda #32
compareByte:
    ldy tempL
    cmp (ptr),y
    bne nextSlot
    inc tempL
    cpy #15
    bne compare
matched:
!if DISK_FIRST {
    ldx offset
    ldy nameLen
    jmp preferDisk
} else {
    clc
    rts
}
nextSlot:
    inc offset
    bne scanEntry
; ptr = directory + 24 * slot. Bytes 0..15 are the padded PETSCII name.
point:
    lda #0
    sta ptr+1
    lda offset
    asl
    rol ptr+1
    adc offset             ; ROL cleared carry
    bcc +
    inc ptr+1
+   ldy #3
-   asl
    rol ptr+1
    dey
    bne -
    sta ptr
    lda ptr+1
    adc #>directory
    sta ptr+1
    clc
    rts
meta:
    lda slot,x
    sta offset
    jsr point
    ldy #recordSize
    lda (ptr),y
    sta rec
    ldy #byteCount
    lda (ptr),y
    sta sizeL
    iny
    lda (ptr),y
    sta sizeH
    rts

loadFail:
    lda #4
    sec
    rts
load:
    lda savedA+1
    bne loadFail
    sta $90
    sta $93
    jsr loadName
!if DRIVE8_FALLBACK {
    bcc +
    lda $b7                   ; boot calls load directly without invoke
    beq loadFail
    ldx #<$f4a5
    ldy #>$f4a5
    jmp foreign
+
} else {
    bcs loadFail
}
    ; Borrow KERNAL's $ac/$ad for the destination during LOAD only.
    lda $ac
    pha
    lda $ad
    pha
!if SECOND_ADDR {
    lda $b9
    bne absolute
    lda $c3
    sta $ac
    lda $c4
    ldy #startAddr+1
    jmp checkDest
absolute:
}
    ldy #startAddr
    lda (ptr),y
    sta $ac
    iny
    lda (ptr),y
checkDest:
    cmp #4
    bcc unwindFail
    sta $ad
    iny
    lda (ptr),y
    sta sizeL
    clc
    adc $ac
    sta oldL
    sta savedX
    iny
    lda (ptr),y
    tax
    adc $ad
!if SECOND_ADDR {
    bcc validEnd
    ora oldL
    bne unwindFail
validEnd:
}
    sta oldH
    sta savedY
    iny
    lda (ptr),y
    bmi unwindFail
    sta bank
    iny
    lda (ptr),y
    sta ptr+1
    ldy #0
    sty ptr
!if COLORRAMFIX {
    jsr mapColor
}
!if C128_FAST {
    lda $d030
    sta oldClock
    ora #1
    sta $d030
}
    jsr copy
!if C128_FAST {
    lda oldClock
    sta $d030
}
    bcc unwind
unwindFail:
    sec
unwind:
    pla
    sta $ad
    pla
    sta $ac
!if SECOND_ADDR {
    bcc +
    jmp loadFail
+
} else {
    bcs loadFail
}
    lda #0
    rts

!if COLORRAMFIX {
mapColor:
    lda #$33
    sta tempL
    lda $ad
    cmp #$d8
    bcc normalMap
    cmp #$dc
    bcs normalMap
    lda oldL
    cmp #1
    lda oldH
    adc #0
    beq normalMap
    cmp #$dd
    bcs normalMap
    lda #$37
    sta tempL
normalMap:
    rts
}
; Translate once per CHKIN or active-channel seek. Only the selected
; stream has a cached bank and byte count. All ten positions stay independent.
prime:
    jsr meta
    lda #0
    sta header
    lda posL,x
    sta tempL
    lda posH,x
    sta tempH
    cmp #$ff
    bne countBytes
    ldy #kind
    lda (ptr),y
    beq countBytes
    lda #0
    sta tempL
    sta tempH
    sec
    sbc posL,x
    sta header
countBytes:
    sec
    lda sizeL
    sbc tempL
    sta leftL
    lda sizeH
    sbc tempH
    sta leftH
    lda rec
    beq +
    lda remain,x
    sta leftL
    lda #0
    sta leftH
+   ; Divide the logical page by 31, folding a carry as 8 banks + 8 pages.
    ldy #sourceBank
    lda (ptr),y
    sta curBank
    iny
    lda (ptr),y
    sec
    sbc #$81
    clc
    adc tempH
    bcc reduce
    adc #7
    tay
    lda curBank
    adc #8
    sta curBank
    tya
reduce:
    cmp #31
    bcc +
    sbc #31
    inc curBank
    bne reduce
+   adc #$81
    sta curPage
    rts

chGet:
    ldx #<$f13e
    bne inputService
chRead:
    ldx #<$f157
inputService:
    lda $99
    cmp #cartDevice
    beq fromCart
    ldy #>$f157
    jmp foreign
fromCart:
    lda #0
    sta $90
    ldx inIndex
    lda sat,x
    cmp #$6f
    bne readData
    ldy statusPos
    lda messages,y
    bne +
    ldy #suffixText-messages
    lda messages,y
+   iny
    sty statusPos
    cmp #13
    beq +
    clc
    rts
+   jsr okStatus
    lda #13
    jmp lastByte
readData:
    lda header
    beq payload
    dec header
    lda slot,x
    sta offset
    jsr point
    inc posL,x
    bne +
    inc posH,x
+   lda #startAddr+1
    sec
    sbc header
    tay
    lda (ptr),y
    clc
    rts
payload:
    lda leftL
    ora leftH
    beq exhausted
    lda curBank
    bmi exhausted
    pha
    lda posL,x
    sta ptr
    lda curPage
    sta ptr+1
    inc posL,x
    bne +
    inc posH,x
    inc curPage
    lda curPage
    cmp #$a0
    bne +
    lda #$81
    sta curPage
    inc curBank
+   lda remain,x
    beq +
    dec remain,x
+   lda leftL
    bne +
    dec leftH
+   dec leftL
    lda leftL
    ora leftH
    bne +
    ldy #64
    sty $90
+   jmp fetchData
exhausted:
    lda #13
lastByte:
    ldy #64
    sty $90
    clc
    rts

chWrite:
    lda $9a
    cmp #cartDevice
    beq +
    ldx #<$f1ca
    ldy #>$f1ca
    jmp foreign
+   lda savedA+1
    ldx cmdLen
    cpx #6
    bcs +
    sta cmd,x
    inc cmdLen
+   clc
    rts

; Position command via OPEN 15 or CHKOUT / CHROUT / CLRCHN.
; P, channel (+96 allowed), record low, high, optional byte (1-based).
execute:
    jsr parseCmd
    lda #0
    sta cmdLen
    rts
parseCmd:
    lda cmd
    cmp #$49
    bne +
    jmp okStatus
+
    cmp #$50
    bne badJump
    lda cmdLen
    cmp #4
    bcc badJump
    cmp #6
    bne +
    lda cmd+5
    cmp #13
    bne badJump
+   jmp parseChannel
badJump:
    jmp syntax
notThere:
    jmp noRecord
parseChannel:
    lda cmd+1
    jsr findSA
    bcs notThere
    lda sat,x
    cmp #$6f
    beq notThere
    jsr meta
    lda rec
    beq notThere
    lda cmd+2
    sec
    sbc #1
    sta tempL
    lda cmd+3
    sbc #0
    sta tempH
    bcc notThere
    lda #0
    ldy cmdLen
    cpy #5
    bcc haveByte
    bne explicitByte
    lda cmd+4
    cmp #13              ; PRINT# with record number only
    bne explicitByte
    lda #0
    beq haveByte
explicitByte:
    lda cmd+4
    beq badByte
    sec
    sbc #1
    cmp rec
    bcs badByte
haveByte:
    sta nameLen
    sta offset
    lda #0
    sta bank
    ldy rec
-   clc
    lda offset
    adc tempL
    sta offset
    lda bank
    adc tempH
    sta bank
    bcs noRecord
    dey
    bne -
    lda offset
    cmp sizeL
    lda bank
    sbc sizeH
    bcs noRecord
    lda offset
    sta posL,x
    lda bank
    sta posH,x
    lda rec
    sec
    sbc nameLen
    sta remain,x
    cpx inIndex
    bne okJump
    lda $99
    cmp #cartDevice
    bne okJump
    jsr prime
okJump:
    jmp okStatus
badByte:
    lda #byteText-messages
    bne setStatus
noRecord:
    lda #recordText-messages
    bne setStatus
syntax:
    lda #syntaxText-messages
    bne setStatus
missing:
    lda #missingText-messages
    bne setStatus
protect:
    lda #protectText-messages
    bne setStatus
okStatus:
    lda #okText-messages
setStatus:
    sta statusPos
    rts
messages:
okText:      !text "00,OK"
suffixText:  !text ",00,00",13
syntaxText:  !text "30,SYNTAX ERROR",0
missingText: !text "62,FILE NOT FOUND",0
protectText: !text "26,WRITE PROTECT ON",0
recordText:  !text "50,RECORD NOT PRESENT",0
byteText:    !text "51,OVERFLOW IN RECORD",0
!if DISK_FIRST {
nameBase = 0
    !source "diskfirst.asm"
} else {
    !align 255,248,0
}
!text "MDX2MIR1"
directory:
!if directory > $9f00 { !error "No space for directory" }
