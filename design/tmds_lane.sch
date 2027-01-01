v {xschem version=3.4.7 file_version=1.2}
G {}
K {}
V {}
S {}
E {}
T {tmds_lane: final 2:1 serializer stage, pre-driver and open-drain output stage (one lane)} -60 -330 0 0 0.6 0.6 {}
T {d0/d1 = ser[0]/ser[1] of rtl/tmds_serializer.v, ck = clk_half. d0 is sent while ck is high, d1 while ck is low.} -60 -290 0 0 0.3 0.3 {}
T {Row 1: clock buffer. Rows 2-4: retiming latches LA (d0), LB and LC (d1). Row 5: differential 2:1 mux.} -60 -262 0 0 0.3 0.3 {}
T {Row 6: pre-driver. Row 7: LV steering pair, tail, HV open-drain cascodes and the AVCC-biased bleeds.} -60 -234 0 0 0.3 0.3 {}
C {ipin.sym} -320 -100 0 0 {name=pin0 lab=d0}
C {ipin.sym} -320 -70 0 0 {name=pin1 lab=d1}
C {ipin.sym} -320 -40 0 0 {name=pin2 lab=ck}
C {ipin.sym} -320 -10 0 0 {name=pin3 lab=vcasc}
C {ipin.sym} -320 20 0 0 {name=pin4 lab=vbn}
C {ipin.sym} -320 50 0 0 {name=pin5 lab=vbl}
C {iopin.sym} -320 80 0 0 {name=pin6 lab=vdd}
C {iopin.sym} -320 110 0 0 {name=pin7 lab=vss}
C {opin.sym} -320 140 0 0 {name=pin8 lab=padp}
C {opin.sym} -320 170 0 0 {name=pin9 lab=padn}
C {sg13g2_pr/sg13_lv_nmos.sym} 0 0 0 0 {name=MNCK1
l=0.13u
w=3u
ng=1
m=1
model=sg13_lv_nmos
spiceprefix=X
}
C {lab_pin.sym} 20 -30 0 1 {name=l1 sig_type=std_logic lab=ckn}
C {lab_pin.sym} 20 30 0 1 {name=l2 sig_type=std_logic lab=vss}
C {lab_pin.sym} 20 0 0 1 {name=l3 sig_type=std_logic lab=vss}
C {lab_pin.sym} -20 0 0 0 {name=l4 sig_type=std_logic lab=ck}
C {sg13g2_pr/sg13_lv_pmos.sym} 220 0 0 0 {name=MPCK1
l=0.13u
w=7.5u
ng=1
m=1
model=sg13_lv_pmos
spiceprefix=X
}
C {lab_pin.sym} 240 -30 0 1 {name=l5 sig_type=std_logic lab=vdd}
C {lab_pin.sym} 240 30 0 1 {name=l6 sig_type=std_logic lab=ckn}
C {lab_pin.sym} 240 0 0 1 {name=l7 sig_type=std_logic lab=vdd}
C {lab_pin.sym} 200 0 0 0 {name=l8 sig_type=std_logic lab=ck}
C {sg13g2_pr/sg13_lv_nmos.sym} 440 0 0 0 {name=MNCK2
l=0.13u
w=3u
ng=1
m=1
model=sg13_lv_nmos
spiceprefix=X
}
C {lab_pin.sym} 460 -30 0 1 {name=l9 sig_type=std_logic lab=ckp}
C {lab_pin.sym} 460 30 0 1 {name=l10 sig_type=std_logic lab=vss}
C {lab_pin.sym} 460 0 0 1 {name=l11 sig_type=std_logic lab=vss}
C {lab_pin.sym} 420 0 0 0 {name=l12 sig_type=std_logic lab=ckn}
C {sg13g2_pr/sg13_lv_pmos.sym} 660 0 0 0 {name=MPCK2
l=0.13u
w=7.5u
ng=1
m=1
model=sg13_lv_pmos
spiceprefix=X
}
C {lab_pin.sym} 680 -30 0 1 {name=l13 sig_type=std_logic lab=vdd}
C {lab_pin.sym} 680 30 0 1 {name=l14 sig_type=std_logic lab=ckp}
C {lab_pin.sym} 680 0 0 1 {name=l15 sig_type=std_logic lab=vdd}
C {lab_pin.sym} 640 0 0 0 {name=l16 sig_type=std_logic lab=ckn}
C {sg13g2_pr/sg13_lv_nmos.sym} 0 170 0 0 {name=MNLAI
l=0.13u
w=1u
ng=1
m=1
model=sg13_lv_nmos
spiceprefix=X
}
C {lab_pin.sym} 20 140 0 1 {name=l17 sig_type=std_logic lab=d0}
C {lab_pin.sym} 20 200 0 1 {name=l18 sig_type=std_logic lab=LA_s}
C {lab_pin.sym} 20 170 0 1 {name=l19 sig_type=std_logic lab=vss}
C {lab_pin.sym} -20 170 0 0 {name=l20 sig_type=std_logic lab=ckn}
C {sg13g2_pr/sg13_lv_pmos.sym} 220 170 0 0 {name=MPLAI
l=0.13u
w=2u
ng=1
m=1
model=sg13_lv_pmos
spiceprefix=X
}
C {lab_pin.sym} 240 140 0 1 {name=l21 sig_type=std_logic lab=LA_s}
C {lab_pin.sym} 240 200 0 1 {name=l22 sig_type=std_logic lab=d0}
C {lab_pin.sym} 240 170 0 1 {name=l23 sig_type=std_logic lab=vdd}
C {lab_pin.sym} 200 170 0 0 {name=l24 sig_type=std_logic lab=ckp}
C {sg13g2_pr/sg13_lv_nmos.sym} 440 170 0 0 {name=MNLAF
l=0.13u
w=1u
ng=1
m=1
model=sg13_lv_nmos
spiceprefix=X
}
C {lab_pin.sym} 460 140 0 1 {name=l25 sig_type=std_logic lab=q0b}
C {lab_pin.sym} 460 200 0 1 {name=l26 sig_type=std_logic lab=vss}
C {lab_pin.sym} 460 170 0 1 {name=l27 sig_type=std_logic lab=vss}
C {lab_pin.sym} 420 170 0 0 {name=l28 sig_type=std_logic lab=LA_s}
C {sg13g2_pr/sg13_lv_pmos.sym} 660 170 0 0 {name=MPLAF
l=0.13u
w=2.5u
ng=1
m=1
model=sg13_lv_pmos
spiceprefix=X
}
C {lab_pin.sym} 680 140 0 1 {name=l29 sig_type=std_logic lab=vdd}
C {lab_pin.sym} 680 200 0 1 {name=l30 sig_type=std_logic lab=q0b}
C {lab_pin.sym} 680 170 0 1 {name=l31 sig_type=std_logic lab=vdd}
C {lab_pin.sym} 640 170 0 0 {name=l32 sig_type=std_logic lab=LA_s}
C {sg13g2_pr/sg13_lv_nmos.sym} 880 170 0 0 {name=MNLAQ
l=0.13u
w=1u
ng=1
m=1
model=sg13_lv_nmos
spiceprefix=X
}
C {lab_pin.sym} 900 140 0 1 {name=l33 sig_type=std_logic lab=q0}
C {lab_pin.sym} 900 200 0 1 {name=l34 sig_type=std_logic lab=vss}
C {lab_pin.sym} 900 170 0 1 {name=l35 sig_type=std_logic lab=vss}
C {lab_pin.sym} 860 170 0 0 {name=l36 sig_type=std_logic lab=q0b}
C {sg13g2_pr/sg13_lv_pmos.sym} 1100 170 0 0 {name=MPLAQ
l=0.13u
w=2.5u
ng=1
m=1
model=sg13_lv_pmos
spiceprefix=X
}
C {lab_pin.sym} 1120 140 0 1 {name=l37 sig_type=std_logic lab=vdd}
C {lab_pin.sym} 1120 200 0 1 {name=l38 sig_type=std_logic lab=q0}
C {lab_pin.sym} 1120 170 0 1 {name=l39 sig_type=std_logic lab=vdd}
C {lab_pin.sym} 1080 170 0 0 {name=l40 sig_type=std_logic lab=q0b}
C {sg13g2_pr/sg13_lv_nmos.sym} 1320 170 0 0 {name=MNLAK
l=0.13u
w=0.5u
ng=1
m=1
model=sg13_lv_nmos
spiceprefix=X
}
C {lab_pin.sym} 1340 140 0 1 {name=l41 sig_type=std_logic lab=q0}
C {lab_pin.sym} 1340 200 0 1 {name=l42 sig_type=std_logic lab=LA_s}
C {lab_pin.sym} 1340 170 0 1 {name=l43 sig_type=std_logic lab=vss}
C {lab_pin.sym} 1300 170 0 0 {name=l44 sig_type=std_logic lab=ckp}
C {sg13g2_pr/sg13_lv_pmos.sym} 1540 170 0 0 {name=MPLAK
l=0.13u
w=1u
ng=1
m=1
model=sg13_lv_pmos
spiceprefix=X
}
C {lab_pin.sym} 1560 140 0 1 {name=l45 sig_type=std_logic lab=LA_s}
C {lab_pin.sym} 1560 200 0 1 {name=l46 sig_type=std_logic lab=q0}
C {lab_pin.sym} 1560 170 0 1 {name=l47 sig_type=std_logic lab=vdd}
C {lab_pin.sym} 1520 170 0 0 {name=l48 sig_type=std_logic lab=ckn}
C {sg13g2_pr/sg13_lv_nmos.sym} 0 340 0 0 {name=MNLBI
l=0.13u
w=1u
ng=1
m=1
model=sg13_lv_nmos
spiceprefix=X
}
C {lab_pin.sym} 20 310 0 1 {name=l49 sig_type=std_logic lab=d1}
C {lab_pin.sym} 20 370 0 1 {name=l50 sig_type=std_logic lab=LB_s}
C {lab_pin.sym} 20 340 0 1 {name=l51 sig_type=std_logic lab=vss}
C {lab_pin.sym} -20 340 0 0 {name=l52 sig_type=std_logic lab=ckn}
C {sg13g2_pr/sg13_lv_pmos.sym} 220 340 0 0 {name=MPLBI
l=0.13u
w=2u
ng=1
m=1
model=sg13_lv_pmos
spiceprefix=X
}
C {lab_pin.sym} 240 310 0 1 {name=l53 sig_type=std_logic lab=LB_s}
C {lab_pin.sym} 240 370 0 1 {name=l54 sig_type=std_logic lab=d1}
C {lab_pin.sym} 240 340 0 1 {name=l55 sig_type=std_logic lab=vdd}
C {lab_pin.sym} 200 340 0 0 {name=l56 sig_type=std_logic lab=ckp}
C {sg13g2_pr/sg13_lv_nmos.sym} 440 340 0 0 {name=MNLBF
l=0.13u
w=1u
ng=1
m=1
model=sg13_lv_nmos
spiceprefix=X
}
C {lab_pin.sym} 460 310 0 1 {name=l57 sig_type=std_logic lab=q1ab}
C {lab_pin.sym} 460 370 0 1 {name=l58 sig_type=std_logic lab=vss}
C {lab_pin.sym} 460 340 0 1 {name=l59 sig_type=std_logic lab=vss}
C {lab_pin.sym} 420 340 0 0 {name=l60 sig_type=std_logic lab=LB_s}
C {sg13g2_pr/sg13_lv_pmos.sym} 660 340 0 0 {name=MPLBF
l=0.13u
w=2.5u
ng=1
m=1
model=sg13_lv_pmos
spiceprefix=X
}
C {lab_pin.sym} 680 310 0 1 {name=l61 sig_type=std_logic lab=vdd}
C {lab_pin.sym} 680 370 0 1 {name=l62 sig_type=std_logic lab=q1ab}
C {lab_pin.sym} 680 340 0 1 {name=l63 sig_type=std_logic lab=vdd}
C {lab_pin.sym} 640 340 0 0 {name=l64 sig_type=std_logic lab=LB_s}
C {sg13g2_pr/sg13_lv_nmos.sym} 880 340 0 0 {name=MNLBQ
l=0.13u
w=1u
ng=1
m=1
model=sg13_lv_nmos
spiceprefix=X
}
C {lab_pin.sym} 900 310 0 1 {name=l65 sig_type=std_logic lab=q1a}
C {lab_pin.sym} 900 370 0 1 {name=l66 sig_type=std_logic lab=vss}
C {lab_pin.sym} 900 340 0 1 {name=l67 sig_type=std_logic lab=vss}
C {lab_pin.sym} 860 340 0 0 {name=l68 sig_type=std_logic lab=q1ab}
C {sg13g2_pr/sg13_lv_pmos.sym} 1100 340 0 0 {name=MPLBQ
l=0.13u
w=2.5u
ng=1
m=1
model=sg13_lv_pmos
spiceprefix=X
}
C {lab_pin.sym} 1120 310 0 1 {name=l69 sig_type=std_logic lab=vdd}
C {lab_pin.sym} 1120 370 0 1 {name=l70 sig_type=std_logic lab=q1a}
C {lab_pin.sym} 1120 340 0 1 {name=l71 sig_type=std_logic lab=vdd}
C {lab_pin.sym} 1080 340 0 0 {name=l72 sig_type=std_logic lab=q1ab}
C {sg13g2_pr/sg13_lv_nmos.sym} 1320 340 0 0 {name=MNLBK
l=0.13u
w=0.5u
ng=1
m=1
model=sg13_lv_nmos
spiceprefix=X
}
C {lab_pin.sym} 1340 310 0 1 {name=l73 sig_type=std_logic lab=q1a}
C {lab_pin.sym} 1340 370 0 1 {name=l74 sig_type=std_logic lab=LB_s}
C {lab_pin.sym} 1340 340 0 1 {name=l75 sig_type=std_logic lab=vss}
C {lab_pin.sym} 1300 340 0 0 {name=l76 sig_type=std_logic lab=ckp}
C {sg13g2_pr/sg13_lv_pmos.sym} 1540 340 0 0 {name=MPLBK
l=0.13u
w=1u
ng=1
m=1
model=sg13_lv_pmos
spiceprefix=X
}
C {lab_pin.sym} 1560 310 0 1 {name=l77 sig_type=std_logic lab=LB_s}
C {lab_pin.sym} 1560 370 0 1 {name=l78 sig_type=std_logic lab=q1a}
C {lab_pin.sym} 1560 340 0 1 {name=l79 sig_type=std_logic lab=vdd}
C {lab_pin.sym} 1520 340 0 0 {name=l80 sig_type=std_logic lab=ckn}
C {sg13g2_pr/sg13_lv_nmos.sym} 0 510 0 0 {name=MNLCI
l=0.13u
w=1u
ng=1
m=1
model=sg13_lv_nmos
spiceprefix=X
}
C {lab_pin.sym} 20 480 0 1 {name=l81 sig_type=std_logic lab=q1a}
C {lab_pin.sym} 20 540 0 1 {name=l82 sig_type=std_logic lab=LC_s}
C {lab_pin.sym} 20 510 0 1 {name=l83 sig_type=std_logic lab=vss}
C {lab_pin.sym} -20 510 0 0 {name=l84 sig_type=std_logic lab=ckp}
C {sg13g2_pr/sg13_lv_pmos.sym} 220 510 0 0 {name=MPLCI
l=0.13u
w=2u
ng=1
m=1
model=sg13_lv_pmos
spiceprefix=X
}
C {lab_pin.sym} 240 480 0 1 {name=l85 sig_type=std_logic lab=LC_s}
C {lab_pin.sym} 240 540 0 1 {name=l86 sig_type=std_logic lab=q1a}
C {lab_pin.sym} 240 510 0 1 {name=l87 sig_type=std_logic lab=vdd}
C {lab_pin.sym} 200 510 0 0 {name=l88 sig_type=std_logic lab=ckn}
C {sg13g2_pr/sg13_lv_nmos.sym} 440 510 0 0 {name=MNLCF
l=0.13u
w=1u
ng=1
m=1
model=sg13_lv_nmos
spiceprefix=X
}
C {lab_pin.sym} 460 480 0 1 {name=l89 sig_type=std_logic lab=q1b}
C {lab_pin.sym} 460 540 0 1 {name=l90 sig_type=std_logic lab=vss}
C {lab_pin.sym} 460 510 0 1 {name=l91 sig_type=std_logic lab=vss}
C {lab_pin.sym} 420 510 0 0 {name=l92 sig_type=std_logic lab=LC_s}
C {sg13g2_pr/sg13_lv_pmos.sym} 660 510 0 0 {name=MPLCF
l=0.13u
w=2.5u
ng=1
m=1
model=sg13_lv_pmos
spiceprefix=X
}
C {lab_pin.sym} 680 480 0 1 {name=l93 sig_type=std_logic lab=vdd}
C {lab_pin.sym} 680 540 0 1 {name=l94 sig_type=std_logic lab=q1b}
C {lab_pin.sym} 680 510 0 1 {name=l95 sig_type=std_logic lab=vdd}
C {lab_pin.sym} 640 510 0 0 {name=l96 sig_type=std_logic lab=LC_s}
C {sg13g2_pr/sg13_lv_nmos.sym} 880 510 0 0 {name=MNLCQ
l=0.13u
w=1u
ng=1
m=1
model=sg13_lv_nmos
spiceprefix=X
}
C {lab_pin.sym} 900 480 0 1 {name=l97 sig_type=std_logic lab=q1}
C {lab_pin.sym} 900 540 0 1 {name=l98 sig_type=std_logic lab=vss}
C {lab_pin.sym} 900 510 0 1 {name=l99 sig_type=std_logic lab=vss}
C {lab_pin.sym} 860 510 0 0 {name=l100 sig_type=std_logic lab=q1b}
C {sg13g2_pr/sg13_lv_pmos.sym} 1100 510 0 0 {name=MPLCQ
l=0.13u
w=2.5u
ng=1
m=1
model=sg13_lv_pmos
spiceprefix=X
}
C {lab_pin.sym} 1120 480 0 1 {name=l101 sig_type=std_logic lab=vdd}
C {lab_pin.sym} 1120 540 0 1 {name=l102 sig_type=std_logic lab=q1}
C {lab_pin.sym} 1120 510 0 1 {name=l103 sig_type=std_logic lab=vdd}
C {lab_pin.sym} 1080 510 0 0 {name=l104 sig_type=std_logic lab=q1b}
C {sg13g2_pr/sg13_lv_nmos.sym} 1320 510 0 0 {name=MNLCK
l=0.13u
w=0.5u
ng=1
m=1
model=sg13_lv_nmos
spiceprefix=X
}
C {lab_pin.sym} 1340 480 0 1 {name=l105 sig_type=std_logic lab=q1}
C {lab_pin.sym} 1340 540 0 1 {name=l106 sig_type=std_logic lab=LC_s}
C {lab_pin.sym} 1340 510 0 1 {name=l107 sig_type=std_logic lab=vss}
C {lab_pin.sym} 1300 510 0 0 {name=l108 sig_type=std_logic lab=ckn}
C {sg13g2_pr/sg13_lv_pmos.sym} 1540 510 0 0 {name=MPLCK
l=0.13u
w=1u
ng=1
m=1
model=sg13_lv_pmos
spiceprefix=X
}
C {lab_pin.sym} 1560 480 0 1 {name=l109 sig_type=std_logic lab=LC_s}
C {lab_pin.sym} 1560 540 0 1 {name=l110 sig_type=std_logic lab=q1}
C {lab_pin.sym} 1560 510 0 1 {name=l111 sig_type=std_logic lab=vdd}
C {lab_pin.sym} 1520 510 0 0 {name=l112 sig_type=std_logic lab=ckp}
C {sg13g2_pr/sg13_lv_nmos.sym} 0 680 0 0 {name=MNXT0
l=0.13u
w=2u
ng=1
m=1
model=sg13_lv_nmos
spiceprefix=X
}
C {lab_pin.sym} 20 650 0 1 {name=l113 sig_type=std_logic lab=q0}
C {lab_pin.sym} 20 710 0 1 {name=l114 sig_type=std_logic lab=mt}
C {lab_pin.sym} 20 680 0 1 {name=l115 sig_type=std_logic lab=vss}
C {lab_pin.sym} -20 680 0 0 {name=l116 sig_type=std_logic lab=ckp}
C {sg13g2_pr/sg13_lv_pmos.sym} 220 680 0 0 {name=MPXT0
l=0.13u
w=4u
ng=1
m=1
model=sg13_lv_pmos
spiceprefix=X
}
C {lab_pin.sym} 240 650 0 1 {name=l117 sig_type=std_logic lab=mt}
C {lab_pin.sym} 240 710 0 1 {name=l118 sig_type=std_logic lab=q0}
C {lab_pin.sym} 240 680 0 1 {name=l119 sig_type=std_logic lab=vdd}
C {lab_pin.sym} 200 680 0 0 {name=l120 sig_type=std_logic lab=ckn}
C {sg13g2_pr/sg13_lv_nmos.sym} 440 680 0 0 {name=MNXT1
l=0.13u
w=2u
ng=1
m=1
model=sg13_lv_nmos
spiceprefix=X
}
C {lab_pin.sym} 460 650 0 1 {name=l121 sig_type=std_logic lab=q1}
C {lab_pin.sym} 460 710 0 1 {name=l122 sig_type=std_logic lab=mt}
C {lab_pin.sym} 460 680 0 1 {name=l123 sig_type=std_logic lab=vss}
C {lab_pin.sym} 420 680 0 0 {name=l124 sig_type=std_logic lab=ckn}
C {sg13g2_pr/sg13_lv_pmos.sym} 660 680 0 0 {name=MPXT1
l=0.13u
w=4u
ng=1
m=1
model=sg13_lv_pmos
spiceprefix=X
}
C {lab_pin.sym} 680 650 0 1 {name=l125 sig_type=std_logic lab=mt}
C {lab_pin.sym} 680 710 0 1 {name=l126 sig_type=std_logic lab=q1}
C {lab_pin.sym} 680 680 0 1 {name=l127 sig_type=std_logic lab=vdd}
C {lab_pin.sym} 640 680 0 0 {name=l128 sig_type=std_logic lab=ckp}
C {sg13g2_pr/sg13_lv_nmos.sym} 880 680 0 0 {name=MNXC0
l=0.13u
w=2u
ng=1
m=1
model=sg13_lv_nmos
spiceprefix=X
}
C {lab_pin.sym} 900 650 0 1 {name=l129 sig_type=std_logic lab=q0b}
C {lab_pin.sym} 900 710 0 1 {name=l130 sig_type=std_logic lab=mc}
C {lab_pin.sym} 900 680 0 1 {name=l131 sig_type=std_logic lab=vss}
C {lab_pin.sym} 860 680 0 0 {name=l132 sig_type=std_logic lab=ckp}
C {sg13g2_pr/sg13_lv_pmos.sym} 1100 680 0 0 {name=MPXC0
l=0.13u
w=4u
ng=1
m=1
model=sg13_lv_pmos
spiceprefix=X
}
C {lab_pin.sym} 1120 650 0 1 {name=l133 sig_type=std_logic lab=mc}
C {lab_pin.sym} 1120 710 0 1 {name=l134 sig_type=std_logic lab=q0b}
C {lab_pin.sym} 1120 680 0 1 {name=l135 sig_type=std_logic lab=vdd}
C {lab_pin.sym} 1080 680 0 0 {name=l136 sig_type=std_logic lab=ckn}
C {sg13g2_pr/sg13_lv_nmos.sym} 1320 680 0 0 {name=MNXC1
l=0.13u
w=2u
ng=1
m=1
model=sg13_lv_nmos
spiceprefix=X
}
C {lab_pin.sym} 1340 650 0 1 {name=l137 sig_type=std_logic lab=q1b}
C {lab_pin.sym} 1340 710 0 1 {name=l138 sig_type=std_logic lab=mc}
C {lab_pin.sym} 1340 680 0 1 {name=l139 sig_type=std_logic lab=vss}
C {lab_pin.sym} 1300 680 0 0 {name=l140 sig_type=std_logic lab=ckn}
C {sg13g2_pr/sg13_lv_pmos.sym} 1540 680 0 0 {name=MPXC1
l=0.13u
w=4u
ng=1
m=1
model=sg13_lv_pmos
spiceprefix=X
}
C {lab_pin.sym} 1560 650 0 1 {name=l141 sig_type=std_logic lab=mc}
C {lab_pin.sym} 1560 710 0 1 {name=l142 sig_type=std_logic lab=q1b}
C {lab_pin.sym} 1560 680 0 1 {name=l143 sig_type=std_logic lab=vdd}
C {lab_pin.sym} 1520 680 0 0 {name=l144 sig_type=std_logic lab=ckp}
C {sg13g2_pr/sg13_lv_nmos.sym} 0 850 0 0 {name=MNDT1
l=0.13u
w=2u
ng=1
m=1
model=sg13_lv_nmos
spiceprefix=X
}
C {lab_pin.sym} 20 820 0 1 {name=l145 sig_type=std_logic lab=pt}
C {lab_pin.sym} 20 880 0 1 {name=l146 sig_type=std_logic lab=vss}
C {lab_pin.sym} 20 850 0 1 {name=l147 sig_type=std_logic lab=vss}
C {lab_pin.sym} -20 850 0 0 {name=l148 sig_type=std_logic lab=mt}
C {sg13g2_pr/sg13_lv_pmos.sym} 220 850 0 0 {name=MPDT1
l=0.13u
w=5u
ng=1
m=1
model=sg13_lv_pmos
spiceprefix=X
}
C {lab_pin.sym} 240 820 0 1 {name=l149 sig_type=std_logic lab=vdd}
C {lab_pin.sym} 240 880 0 1 {name=l150 sig_type=std_logic lab=pt}
C {lab_pin.sym} 240 850 0 1 {name=l151 sig_type=std_logic lab=vdd}
C {lab_pin.sym} 200 850 0 0 {name=l152 sig_type=std_logic lab=mt}
C {sg13g2_pr/sg13_lv_nmos.sym} 440 850 0 0 {name=MNDC1
l=0.13u
w=2u
ng=1
m=1
model=sg13_lv_nmos
spiceprefix=X
}
C {lab_pin.sym} 460 820 0 1 {name=l153 sig_type=std_logic lab=pc}
C {lab_pin.sym} 460 880 0 1 {name=l154 sig_type=std_logic lab=vss}
C {lab_pin.sym} 460 850 0 1 {name=l155 sig_type=std_logic lab=vss}
C {lab_pin.sym} 420 850 0 0 {name=l156 sig_type=std_logic lab=mc}
C {sg13g2_pr/sg13_lv_pmos.sym} 660 850 0 0 {name=MPDC1
l=0.13u
w=5u
ng=1
m=1
model=sg13_lv_pmos
spiceprefix=X
}
C {lab_pin.sym} 680 820 0 1 {name=l157 sig_type=std_logic lab=vdd}
C {lab_pin.sym} 680 880 0 1 {name=l158 sig_type=std_logic lab=pc}
C {lab_pin.sym} 680 850 0 1 {name=l159 sig_type=std_logic lab=vdd}
C {lab_pin.sym} 640 850 0 0 {name=l160 sig_type=std_logic lab=mc}
C {sg13g2_pr/sg13_lv_nmos.sym} 880 850 0 0 {name=MNXA
l=0.13u
w=0.5u
ng=1
m=1
model=sg13_lv_nmos
spiceprefix=X
}
C {lab_pin.sym} 900 820 0 1 {name=l161 sig_type=std_logic lab=pc}
C {lab_pin.sym} 900 880 0 1 {name=l162 sig_type=std_logic lab=vss}
C {lab_pin.sym} 900 850 0 1 {name=l163 sig_type=std_logic lab=vss}
C {lab_pin.sym} 860 850 0 0 {name=l164 sig_type=std_logic lab=pt}
C {sg13g2_pr/sg13_lv_pmos.sym} 1100 850 0 0 {name=MPXA
l=0.13u
w=1.2u
ng=1
m=1
model=sg13_lv_pmos
spiceprefix=X
}
C {lab_pin.sym} 1120 820 0 1 {name=l165 sig_type=std_logic lab=vdd}
C {lab_pin.sym} 1120 880 0 1 {name=l166 sig_type=std_logic lab=pc}
C {lab_pin.sym} 1120 850 0 1 {name=l167 sig_type=std_logic lab=vdd}
C {lab_pin.sym} 1080 850 0 0 {name=l168 sig_type=std_logic lab=pt}
C {sg13g2_pr/sg13_lv_nmos.sym} 1320 850 0 0 {name=MNXB
l=0.13u
w=0.5u
ng=1
m=1
model=sg13_lv_nmos
spiceprefix=X
}
C {lab_pin.sym} 1340 820 0 1 {name=l169 sig_type=std_logic lab=pt}
C {lab_pin.sym} 1340 880 0 1 {name=l170 sig_type=std_logic lab=vss}
C {lab_pin.sym} 1340 850 0 1 {name=l171 sig_type=std_logic lab=vss}
C {lab_pin.sym} 1300 850 0 0 {name=l172 sig_type=std_logic lab=pc}
C {sg13g2_pr/sg13_lv_pmos.sym} 1540 850 0 0 {name=MPXB
l=0.13u
w=1.2u
ng=1
m=1
model=sg13_lv_pmos
spiceprefix=X
}
C {lab_pin.sym} 1560 820 0 1 {name=l173 sig_type=std_logic lab=vdd}
C {lab_pin.sym} 1560 880 0 1 {name=l174 sig_type=std_logic lab=pt}
C {lab_pin.sym} 1560 850 0 1 {name=l175 sig_type=std_logic lab=vdd}
C {lab_pin.sym} 1520 850 0 0 {name=l176 sig_type=std_logic lab=pc}
C {sg13g2_pr/sg13_lv_nmos.sym} 1760 850 0 0 {name=MNDT2
l=0.13u
w=1.2u
ng=2
m=1
model=sg13_lv_nmos
spiceprefix=X
}
C {lab_pin.sym} 1780 820 0 1 {name=l177 sig_type=std_logic lab=gn}
C {lab_pin.sym} 1780 880 0 1 {name=l178 sig_type=std_logic lab=vss}
C {lab_pin.sym} 1780 850 0 1 {name=l179 sig_type=std_logic lab=vss}
C {lab_pin.sym} 1740 850 0 0 {name=l180 sig_type=std_logic lab=pt}
C {sg13g2_pr/sg13_lv_pmos.sym} 1980 850 0 0 {name=MPDT2
l=0.13u
w=5.6u
ng=2
m=1
model=sg13_lv_pmos
spiceprefix=X
}
C {lab_pin.sym} 2000 820 0 1 {name=l181 sig_type=std_logic lab=vdd}
C {lab_pin.sym} 2000 880 0 1 {name=l182 sig_type=std_logic lab=gn}
C {lab_pin.sym} 2000 850 0 1 {name=l183 sig_type=std_logic lab=vdd}
C {lab_pin.sym} 1960 850 0 0 {name=l184 sig_type=std_logic lab=pt}
C {sg13g2_pr/sg13_lv_nmos.sym} 0 1020 0 0 {name=MNDC2
l=0.13u
w=1.2u
ng=2
m=1
model=sg13_lv_nmos
spiceprefix=X
}
C {lab_pin.sym} 20 990 0 1 {name=l185 sig_type=std_logic lab=gp}
C {lab_pin.sym} 20 1050 0 1 {name=l186 sig_type=std_logic lab=vss}
C {lab_pin.sym} 20 1020 0 1 {name=l187 sig_type=std_logic lab=vss}
C {lab_pin.sym} -20 1020 0 0 {name=l188 sig_type=std_logic lab=pc}
C {sg13g2_pr/sg13_lv_pmos.sym} 220 1020 0 0 {name=MPDC2
l=0.13u
w=5.6u
ng=2
m=1
model=sg13_lv_pmos
spiceprefix=X
}
C {lab_pin.sym} 240 990 0 1 {name=l189 sig_type=std_logic lab=vdd}
C {lab_pin.sym} 240 1050 0 1 {name=l190 sig_type=std_logic lab=gp}
C {lab_pin.sym} 240 1020 0 1 {name=l191 sig_type=std_logic lab=vdd}
C {lab_pin.sym} 200 1020 0 0 {name=l192 sig_type=std_logic lab=pc}
C {sg13g2_pr/sg13_lv_nmos.sym} 0 1190 0 0 {name=MSWP
l=0.13u
w=200u
ng=40
m=1
model=sg13_lv_nmos
spiceprefix=X
}
C {lab_pin.sym} 20 1160 0 1 {name=l193 sig_type=std_logic lab=midp}
C {lab_pin.sym} 20 1220 0 1 {name=l194 sig_type=std_logic lab=tail}
C {lab_pin.sym} 20 1190 0 1 {name=l195 sig_type=std_logic lab=vss}
C {lab_pin.sym} -20 1190 0 0 {name=l196 sig_type=std_logic lab=gp}
C {sg13g2_pr/sg13_lv_nmos.sym} 220 1190 0 0 {name=MSWN
l=0.13u
w=200u
ng=40
m=1
model=sg13_lv_nmos
spiceprefix=X
}
C {lab_pin.sym} 240 1160 0 1 {name=l197 sig_type=std_logic lab=midn}
C {lab_pin.sym} 240 1220 0 1 {name=l198 sig_type=std_logic lab=tail}
C {lab_pin.sym} 240 1190 0 1 {name=l199 sig_type=std_logic lab=vss}
C {lab_pin.sym} 200 1190 0 0 {name=l200 sig_type=std_logic lab=gn}
C {sg13g2_pr/sg13_lv_nmos.sym} 440 1190 0 0 {name=MTAIL
l=1u
w=10u
ng=2
m=160
model=sg13_lv_nmos
spiceprefix=X
}
C {lab_pin.sym} 460 1160 0 1 {name=l201 sig_type=std_logic lab=tail}
C {lab_pin.sym} 460 1220 0 1 {name=l202 sig_type=std_logic lab=vss}
C {lab_pin.sym} 460 1190 0 1 {name=l203 sig_type=std_logic lab=vss}
C {lab_pin.sym} 420 1190 0 0 {name=l204 sig_type=std_logic lab=vbn}
C {sg13g2_pr/sg13_hv_nmos.sym} 660 1190 0 0 {name=MCP
l=0.45u
w=300u
ng=30
m=1
model=sg13_hv_nmos
spiceprefix=X
}
C {lab_pin.sym} 680 1160 0 1 {name=l205 sig_type=std_logic lab=padp}
C {lab_pin.sym} 680 1220 0 1 {name=l206 sig_type=std_logic lab=midp}
C {lab_pin.sym} 680 1190 0 1 {name=l207 sig_type=std_logic lab=vss}
C {lab_pin.sym} 640 1190 0 0 {name=l208 sig_type=std_logic lab=vcasc}
C {sg13g2_pr/sg13_hv_nmos.sym} 880 1190 0 0 {name=MCN
l=0.45u
w=300u
ng=30
m=1
model=sg13_hv_nmos
spiceprefix=X
}
C {lab_pin.sym} 900 1160 0 1 {name=l209 sig_type=std_logic lab=padn}
C {lab_pin.sym} 900 1220 0 1 {name=l210 sig_type=std_logic lab=midn}
C {lab_pin.sym} 900 1190 0 1 {name=l211 sig_type=std_logic lab=vss}
C {lab_pin.sym} 860 1190 0 0 {name=l212 sig_type=std_logic lab=vcasc}
C {sg13g2_pr/sg13_hv_nmos.sym} 1100 1190 0 0 {name=MBLP
l=2u
w=2u
ng=1
m=12
model=sg13_hv_nmos
spiceprefix=X
}
C {lab_pin.sym} 1120 1160 0 1 {name=l213 sig_type=std_logic lab=midp}
C {lab_pin.sym} 1120 1220 0 1 {name=l214 sig_type=std_logic lab=vss}
C {lab_pin.sym} 1120 1190 0 1 {name=l215 sig_type=std_logic lab=vss}
C {lab_pin.sym} 1080 1190 0 0 {name=l216 sig_type=std_logic lab=vbl}
C {sg13g2_pr/sg13_hv_nmos.sym} 1320 1190 0 0 {name=MBLN
l=2u
w=2u
ng=1
m=12
model=sg13_hv_nmos
spiceprefix=X
}
C {lab_pin.sym} 1340 1160 0 1 {name=l217 sig_type=std_logic lab=midn}
C {lab_pin.sym} 1340 1220 0 1 {name=l218 sig_type=std_logic lab=vss}
C {lab_pin.sym} 1340 1190 0 1 {name=l219 sig_type=std_logic lab=vss}
C {lab_pin.sym} 1300 1190 0 0 {name=l220 sig_type=std_logic lab=vbl}
