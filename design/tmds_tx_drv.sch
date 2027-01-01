v {xschem version=3.4.7 file_version=1.2}
G {}
K {}
V {}
S {}
E {}
T {tmds_tx_drv: three data lanes, the clock lane and the shared bias} -60 -330 0 0 0.6 0.6 {}
T {Lanes 0-2 are the data channels of spec section 1; lane c carries the forwarded-clock character through the same cell.} -60 -290 0 0 0.3 0.3 {}
T {vdd = VDD1V2 (serializer stage, pre-driver). avcc = the 3.3 V pin that feeds only the bias cell. The pads are open drain.} -60 -262 0 0 0.3 0.3 {}
C {ipin.sym} -320 -100 0 0 {name=pin0 lab=ck}
C {ipin.sym} -320 -70 0 0 {name=pin1 lab=d0_0}
C {ipin.sym} -320 -40 0 0 {name=pin2 lab=d1_0}
C {ipin.sym} -320 -10 0 0 {name=pin3 lab=d0_1}
C {ipin.sym} -320 20 0 0 {name=pin4 lab=d1_1}
C {ipin.sym} -320 50 0 0 {name=pin5 lab=d0_2}
C {ipin.sym} -320 80 0 0 {name=pin6 lab=d1_2}
C {ipin.sym} -320 110 0 0 {name=pin7 lab=d0_c}
C {ipin.sym} -320 140 0 0 {name=pin8 lab=d1_c}
C {ipin.sym} -320 170 0 0 {name=pin9 lab=vref}
C {iopin.sym} -320 200 0 0 {name=pin10 lab=rext}
C {iopin.sym} -320 230 0 0 {name=pin11 lab=avcc}
C {iopin.sym} -320 260 0 0 {name=pin12 lab=vdd}
C {iopin.sym} -320 290 0 0 {name=pin13 lab=vss}
C {opin.sym} -320 320 0 0 {name=pin14 lab=tx0p}
C {opin.sym} -320 350 0 0 {name=pin15 lab=tx0n}
C {opin.sym} -320 380 0 0 {name=pin16 lab=tx1p}
C {opin.sym} -320 410 0 0 {name=pin17 lab=tx1n}
C {opin.sym} -320 440 0 0 {name=pin18 lab=tx2p}
C {opin.sym} -320 470 0 0 {name=pin19 lab=tx2n}
C {opin.sym} -320 500 0 0 {name=pin20 lab=txcp}
C {opin.sym} -320 530 0 0 {name=pin21 lab=txcn}
C {tmds_lane.sym} 100 0 0 0 {name=xlane0}
C {lab_pin.sym} 0 -70 0 0 {name=l1 sig_type=std_logic lab=d0_0}
C {lab_pin.sym} 0 -50 0 0 {name=l2 sig_type=std_logic lab=d1_0}
C {lab_pin.sym} 0 -30 0 0 {name=l3 sig_type=std_logic lab=ck}
C {lab_pin.sym} 0 -10 0 0 {name=l4 sig_type=std_logic lab=vcasc}
C {lab_pin.sym} 0 10 0 0 {name=l5 sig_type=std_logic lab=vbn}
C {lab_pin.sym} 0 30 0 0 {name=l6 sig_type=std_logic lab=vbl}
C {lab_pin.sym} 0 50 0 0 {name=l7 sig_type=std_logic lab=vdd}
C {lab_pin.sym} 0 70 0 0 {name=l8 sig_type=std_logic lab=vss}
C {lab_pin.sym} 200 -10 0 1 {name=l9 sig_type=std_logic lab=tx0p}
C {lab_pin.sym} 200 10 0 1 {name=l10 sig_type=std_logic lab=tx0n}
C {tmds_lane.sym} 540 0 0 0 {name=xlane1}
C {lab_pin.sym} 440 -70 0 0 {name=l11 sig_type=std_logic lab=d0_1}
C {lab_pin.sym} 440 -50 0 0 {name=l12 sig_type=std_logic lab=d1_1}
C {lab_pin.sym} 440 -30 0 0 {name=l13 sig_type=std_logic lab=ck}
C {lab_pin.sym} 440 -10 0 0 {name=l14 sig_type=std_logic lab=vcasc}
C {lab_pin.sym} 440 10 0 0 {name=l15 sig_type=std_logic lab=vbn}
C {lab_pin.sym} 440 30 0 0 {name=l16 sig_type=std_logic lab=vbl}
C {lab_pin.sym} 440 50 0 0 {name=l17 sig_type=std_logic lab=vdd}
C {lab_pin.sym} 440 70 0 0 {name=l18 sig_type=std_logic lab=vss}
C {lab_pin.sym} 640 -10 0 1 {name=l19 sig_type=std_logic lab=tx1p}
C {lab_pin.sym} 640 10 0 1 {name=l20 sig_type=std_logic lab=tx1n}
C {tmds_lane.sym} 980 0 0 0 {name=xlane2}
C {lab_pin.sym} 880 -70 0 0 {name=l21 sig_type=std_logic lab=d0_2}
C {lab_pin.sym} 880 -50 0 0 {name=l22 sig_type=std_logic lab=d1_2}
C {lab_pin.sym} 880 -30 0 0 {name=l23 sig_type=std_logic lab=ck}
C {lab_pin.sym} 880 -10 0 0 {name=l24 sig_type=std_logic lab=vcasc}
C {lab_pin.sym} 880 10 0 0 {name=l25 sig_type=std_logic lab=vbn}
C {lab_pin.sym} 880 30 0 0 {name=l26 sig_type=std_logic lab=vbl}
C {lab_pin.sym} 880 50 0 0 {name=l27 sig_type=std_logic lab=vdd}
C {lab_pin.sym} 880 70 0 0 {name=l28 sig_type=std_logic lab=vss}
C {lab_pin.sym} 1080 -10 0 1 {name=l29 sig_type=std_logic lab=tx2p}
C {lab_pin.sym} 1080 10 0 1 {name=l30 sig_type=std_logic lab=tx2n}
C {tmds_lane.sym} 1420 0 0 0 {name=xlanec}
C {lab_pin.sym} 1320 -70 0 0 {name=l31 sig_type=std_logic lab=d0_c}
C {lab_pin.sym} 1320 -50 0 0 {name=l32 sig_type=std_logic lab=d1_c}
C {lab_pin.sym} 1320 -30 0 0 {name=l33 sig_type=std_logic lab=ck}
C {lab_pin.sym} 1320 -10 0 0 {name=l34 sig_type=std_logic lab=vcasc}
C {lab_pin.sym} 1320 10 0 0 {name=l35 sig_type=std_logic lab=vbn}
C {lab_pin.sym} 1320 30 0 0 {name=l36 sig_type=std_logic lab=vbl}
C {lab_pin.sym} 1320 50 0 0 {name=l37 sig_type=std_logic lab=vdd}
C {lab_pin.sym} 1320 70 0 0 {name=l38 sig_type=std_logic lab=vss}
C {lab_pin.sym} 1520 -10 0 1 {name=l39 sig_type=std_logic lab=txcp}
C {lab_pin.sym} 1520 10 0 1 {name=l40 sig_type=std_logic lab=txcn}
C {tmds_bias.sym} 1860 0 0 0 {name=xbias}
C {lab_pin.sym} 1760 -30 0 0 {name=l41 sig_type=std_logic lab=vref}
C {lab_pin.sym} 1760 -10 0 0 {name=l42 sig_type=std_logic lab=rext}
C {lab_pin.sym} 1760 10 0 0 {name=l43 sig_type=std_logic lab=avcc}
C {lab_pin.sym} 1760 30 0 0 {name=l44 sig_type=std_logic lab=vss}
C {lab_pin.sym} 1960 -20 0 1 {name=l45 sig_type=std_logic lab=vcasc}
C {lab_pin.sym} 1960 0 0 1 {name=l46 sig_type=std_logic lab=vbn}
C {lab_pin.sym} 1960 20 0 1 {name=l47 sig_type=std_logic lab=vbl}
