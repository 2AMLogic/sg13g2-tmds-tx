// One lane, with the serializer's two DDR inputs exposed to the testbench.
module channel (
    input wire clk_pix, clk_bit, rst, de,
    input wire [7:0] data,
    input wire [1:0] ctrl,
    output wire [9:0] tmds,
    output wire clk_half,
    output wire [1:0] ser
);
    tmds_encoder encoder(.clk(clk_pix), .rst(rst), .de(de), .data(data),
                         .ctrl(ctrl), .tmds(tmds));
    tmds_serializer serializer(.clk_bit(clk_bit), .clk_pix(clk_pix), .rst(rst),
                               .tmds(tmds), .clk_half(clk_half), .ser(ser));
endmodule
