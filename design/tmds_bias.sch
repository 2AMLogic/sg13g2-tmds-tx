v {xschem version=3.4.7 file_version=1.2}
G {}
K {}
V {}
S {}
E {}
T {tmds_bias: cascode-gate network, V-to-I and tail reference (AVCC domain, no VDD1V2 pin)} -60 -330 0 0 0.6 0.6 {}
T {Row 1: AVCC stack. vcasc = (AVCC + VGS of MSN) / 2; vbl biases the bleeds and the OTA tail. MOS capacitors hold the ratio on fast AVCC edges.} -60 -290 0 0 0.3 0.3 {}
T {Row 2: V-to-I. The OTA forces VREF on the REXT pin (external resistor to ground); MP1/MP2 copy the current into the LV diode MND (vbn).} -60 -262 0 0 0.3 0.3 {}
C {ipin.sym} -320 -100 0 0 {name=pin0 lab=vref}
C {iopin.sym} -320 -70 0 0 {name=pin1 lab=rext}
C {iopin.sym} -320 -40 0 0 {name=pin2 lab=avcc}
C {iopin.sym} -320 -10 0 0 {name=pin3 lab=vss}
C {opin.sym} -320 20 0 0 {name=pin4 lab=vcasc}
C {opin.sym} -320 50 0 0 {name=pin5 lab=vbn}
C {opin.sym} -320 80 0 0 {name=pin6 lab=vbl}
C {sg13g2_pr/sg13_hv_pmos.sym} 0 0 0 0 {name=MS1
l=8u
w=2u
ng=1
m=1
model=sg13_hv_pmos
spiceprefix=X
}
C {lab_pin.sym} 20 -30 0 1 {name=l1 sig_type=std_logic lab=avcc}
C {lab_pin.sym} 20 30 0 1 {name=l2 sig_type=std_logic lab=vcasc}
C {lab_pin.sym} 20 0 0 1 {name=l3 sig_type=std_logic lab=avcc}
C {lab_pin.sym} -20 0 0 0 {name=l4 sig_type=std_logic lab=vcasc}
C {sg13g2_pr/sg13_hv_pmos.sym} 220 0 0 0 {name=MS2
l=8u
w=6u
ng=1
m=1
model=sg13_hv_pmos
spiceprefix=X
}
C {lab_pin.sym} 240 -30 0 1 {name=l5 sig_type=std_logic lab=vcasc}
C {lab_pin.sym} 240 30 0 1 {name=l6 sig_type=std_logic lab=vbl}
C {lab_pin.sym} 240 0 0 1 {name=l7 sig_type=std_logic lab=vcasc}
C {lab_pin.sym} 200 0 0 0 {name=l8 sig_type=std_logic lab=vbl}
C {sg13g2_pr/sg13_hv_nmos.sym} 440 0 0 0 {name=MSN
l=2u
w=2u
ng=1
m=1
model=sg13_hv_nmos
spiceprefix=X
}
C {lab_pin.sym} 460 -30 0 1 {name=l9 sig_type=std_logic lab=vbl}
C {lab_pin.sym} 460 30 0 1 {name=l10 sig_type=std_logic lab=vss}
C {lab_pin.sym} 460 0 0 1 {name=l11 sig_type=std_logic lab=vss}
C {lab_pin.sym} 420 0 0 0 {name=l12 sig_type=std_logic lab=vbl}
C {sg13g2_pr/sg13_hv_pmos.sym} 660 0 0 0 {name=MCT
l=10u
w=10u
ng=1
m=24
model=sg13_hv_pmos
spiceprefix=X
}
C {lab_pin.sym} 680 -30 0 1 {name=l13 sig_type=std_logic lab=avcc}
C {lab_pin.sym} 680 30 0 1 {name=l14 sig_type=std_logic lab=avcc}
C {lab_pin.sym} 680 0 0 1 {name=l15 sig_type=std_logic lab=avcc}
C {lab_pin.sym} 640 0 0 0 {name=l16 sig_type=std_logic lab=vcasc}
C {sg13g2_pr/sg13_hv_nmos.sym} 880 0 0 0 {name=MCB
l=10u
w=10u
ng=1
m=16
model=sg13_hv_nmos
spiceprefix=X
}
C {lab_pin.sym} 900 -30 0 1 {name=l17 sig_type=std_logic lab=vss}
C {lab_pin.sym} 900 30 0 1 {name=l18 sig_type=std_logic lab=vss}
C {lab_pin.sym} 900 0 0 1 {name=l19 sig_type=std_logic lab=vss}
C {lab_pin.sym} 860 0 0 0 {name=l20 sig_type=std_logic lab=vcasc}
C {sg13g2_pr/sg13_hv_nmos.sym} 0 170 0 0 {name=MT5
l=2u
w=2u
ng=1
m=4
model=sg13_hv_nmos
spiceprefix=X
}
C {lab_pin.sym} 20 140 0 1 {name=l21 sig_type=std_logic lab=otail}
C {lab_pin.sym} 20 200 0 1 {name=l22 sig_type=std_logic lab=vss}
C {lab_pin.sym} 20 170 0 1 {name=l23 sig_type=std_logic lab=vss}
C {lab_pin.sym} -20 170 0 0 {name=l24 sig_type=std_logic lab=vbl}
C {sg13g2_pr/sg13_hv_nmos.sym} 220 170 0 0 {name=M1
l=1u
w=20u
ng=2
m=2
model=sg13_hv_nmos
spiceprefix=X
}
C {lab_pin.sym} 240 140 0 1 {name=l25 sig_type=std_logic lab=omir}
C {lab_pin.sym} 240 200 0 1 {name=l26 sig_type=std_logic lab=otail}
C {lab_pin.sym} 240 170 0 1 {name=l27 sig_type=std_logic lab=vss}
C {lab_pin.sym} 200 170 0 0 {name=l28 sig_type=std_logic lab=vref}
C {sg13g2_pr/sg13_hv_nmos.sym} 440 170 0 0 {name=M2
l=1u
w=20u
ng=2
m=2
model=sg13_hv_nmos
spiceprefix=X
}
C {lab_pin.sym} 460 140 0 1 {name=l29 sig_type=std_logic lab=oout}
C {lab_pin.sym} 460 200 0 1 {name=l30 sig_type=std_logic lab=otail}
C {lab_pin.sym} 460 170 0 1 {name=l31 sig_type=std_logic lab=vss}
C {lab_pin.sym} 420 170 0 0 {name=l32 sig_type=std_logic lab=rext}
C {sg13g2_pr/sg13_hv_pmos.sym} 660 170 0 0 {name=M3
l=2u
w=10u
ng=1
m=2
model=sg13_hv_pmos
spiceprefix=X
}
C {lab_pin.sym} 680 140 0 1 {name=l33 sig_type=std_logic lab=avcc}
C {lab_pin.sym} 680 200 0 1 {name=l34 sig_type=std_logic lab=omir}
C {lab_pin.sym} 680 170 0 1 {name=l35 sig_type=std_logic lab=avcc}
C {lab_pin.sym} 640 170 0 0 {name=l36 sig_type=std_logic lab=omir}
C {sg13g2_pr/sg13_hv_pmos.sym} 880 170 0 0 {name=M4
l=2u
w=10u
ng=1
m=2
model=sg13_hv_pmos
spiceprefix=X
}
C {lab_pin.sym} 900 140 0 1 {name=l37 sig_type=std_logic lab=avcc}
C {lab_pin.sym} 900 200 0 1 {name=l38 sig_type=std_logic lab=oout}
C {lab_pin.sym} 900 170 0 1 {name=l39 sig_type=std_logic lab=avcc}
C {lab_pin.sym} 860 170 0 0 {name=l40 sig_type=std_logic lab=omir}
C {sg13g2_pr/sg13_hv_nmos.sym} 1100 170 0 0 {name=MCC
l=10u
w=10u
ng=1
m=4
model=sg13_hv_nmos
spiceprefix=X
}
C {lab_pin.sym} 1120 140 0 1 {name=l41 sig_type=std_logic lab=vss}
C {lab_pin.sym} 1120 200 0 1 {name=l42 sig_type=std_logic lab=vss}
C {lab_pin.sym} 1120 170 0 1 {name=l43 sig_type=std_logic lab=vss}
C {lab_pin.sym} 1080 170 0 0 {name=l44 sig_type=std_logic lab=oout}
C {sg13g2_pr/sg13_hv_nmos.sym} 1320 170 0 0 {name=MF
l=0.5u
w=40u
ng=4
m=1
model=sg13_hv_nmos
spiceprefix=X
}
C {lab_pin.sym} 1340 140 0 1 {name=l45 sig_type=std_logic lab=pdio}
C {lab_pin.sym} 1340 200 0 1 {name=l46 sig_type=std_logic lab=rext}
C {lab_pin.sym} 1340 170 0 1 {name=l47 sig_type=std_logic lab=vss}
C {lab_pin.sym} 1300 170 0 0 {name=l48 sig_type=std_logic lab=oout}
C {sg13g2_pr/sg13_hv_pmos.sym} 1540 170 0 0 {name=MP1
l=2u
w=10u
ng=1
m=12
model=sg13_hv_pmos
spiceprefix=X
}
C {lab_pin.sym} 1560 140 0 1 {name=l49 sig_type=std_logic lab=avcc}
C {lab_pin.sym} 1560 200 0 1 {name=l50 sig_type=std_logic lab=pdio}
C {lab_pin.sym} 1560 170 0 1 {name=l51 sig_type=std_logic lab=avcc}
C {lab_pin.sym} 1520 170 0 0 {name=l52 sig_type=std_logic lab=pdio}
C {sg13g2_pr/sg13_hv_pmos.sym} 1760 170 0 0 {name=MP2
l=2u
w=10u
ng=1
m=12
model=sg13_hv_pmos
spiceprefix=X
}
C {lab_pin.sym} 1780 140 0 1 {name=l53 sig_type=std_logic lab=avcc}
C {lab_pin.sym} 1780 200 0 1 {name=l54 sig_type=std_logic lab=vbn}
C {lab_pin.sym} 1780 170 0 1 {name=l55 sig_type=std_logic lab=avcc}
C {lab_pin.sym} 1740 170 0 0 {name=l56 sig_type=std_logic lab=pdio}
C {sg13g2_pr/sg13_lv_nmos.sym} 1980 170 0 0 {name=MND
l=1u
w=10u
ng=2
m=4
model=sg13_lv_nmos
spiceprefix=X
}
C {lab_pin.sym} 2000 140 0 1 {name=l57 sig_type=std_logic lab=vbn}
C {lab_pin.sym} 2000 200 0 1 {name=l58 sig_type=std_logic lab=vss}
C {lab_pin.sym} 2000 170 0 1 {name=l59 sig_type=std_logic lab=vss}
C {lab_pin.sym} 1960 170 0 0 {name=l60 sig_type=std_logic lab=vbn}
