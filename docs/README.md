# Giá thuê HomeSpace · Bốn tiêu chí, chín biểu đồ và một sơ đồ quy trình

Mô hình Random Forest gợi ý **giá rao theo tháng**. Bộ dữ liệu có 3.000 tin mô phỏng tại 31 phường, xã ở TP.HCM. Kết quả dưới đây chỉ đo sai số trên bộ mẫu này.

| Tiêu chí | Ví dụ | Cách biểu diễn |
|---|---|---|
| Loại nhà | Căn hộ | Ba cột phòng trọ, căn hộ, nhà nguyên căn ghi `0, 1, 0` |
| Vị trí | Một căn ở Bà Điểm | Hai cột vĩ độ và kinh độ |
| Diện tích sử dụng | 65 m² | Một cột diện tích |
| Nội thất | Đầy đủ | Một cột mức nội thất từ 0 đến 4 |

**Bốn tiêu chí tạo thành bảy cột số.** Phường và vùng giúp chia dữ liệu, lọc giá và lập bảng tra so sánh. Mô hình nhận tọa độ từng tin, không nhận tên phường, khoảng cách tới trung tâm, số phòng ngủ, số phòng tắm hay tiện ích.

**Nên đọc theo thứ tự nào?** Xem [sơ đồ quy trình](#quy-trinh) để phân biệt tập học và hai tập kiểm tra. Hình 1–4 mô tả giá rao, hình 5–9 giải thích kết quả dự đoán. Nếu muốn biết bao nhiêu tin lệch dưới 10%, xem [hình 7](#phan-bo).

[Theo dõi hai căn hộ 65 m² qua từng bước](HUONG_DAN_TRAIN.md) để hiểu một cây chọn nhánh và cách tính giá từ dự đoán của 200 cây.

## Hình 1 · Một mét vuông ở mỗi vùng có giá bao nhiêu?

![Trung vị đơn giá theo vùng và loại nhà](../price/3_evaluation/figures/01_price_by_zone.png)

Nhìn ba cột **căn hộ** ở giữa. Đọc từ trái sang phải, đơn giá trung vị lần lượt khoảng **258.000, 166.000 và 103.000 đồng/m²/tháng** ở trung tâm, vành đai và ngoại thành. Trung vị là mức ở giữa khi xếp các đơn giá từ thấp đến cao.

Hình này dùng giá rao có sẵn trong CSV. Với mỗi loại nhà có 300 tin trung tâm, 450 tin vành đai và 250 tin ngoại thành. Các cột cho biết mức điển hình, không cho biết giá từng tin phân tán bao nhiêu.

## Hình 2 · Cùng diện tích thì tiền thuê có giống nhau?

![Giá rao theo tháng của một nghìn phòng trọ](../price/3_evaluation/figures/02_price_by_area.png)

Mỗi chấm là một phòng trọ. Trục ngang là diện tích, trục dọc là **tổng tiền thuê theo tháng**. Đặt mắt tại 30 m² rồi nhìn thẳng lên. Các chấm có độ cao khác nhau dù cùng diện tích.

| Phòng trọ 30 m² | Số tin | Giá rao trung vị mỗi tháng |
|---|---:|---:|
| Trung tâm | 14 | 7,125 triệu đồng |
| Vành đai | 21 | 4,35 triệu đồng |
| Ngoại thành | 13 | 2,6 triệu đồng |

Các phòng lớn thường có giá rao cao hơn trong cùng vùng. Giữ cố định loại nhà giúp nhìn rõ mối liên hệ giữa diện tích và tiền thuê.

## Hình 3 · Dữ liệu ở đâu và khu vực nào được giữ riêng?

![Tọa độ trung bình và đơn giá trung vị của 31 phường, xã](../price/3_evaluation/figures/03_price_map.png)

Trục ngang là kinh độ, trục dọc là vĩ độ. **Mỗi chấm gộp các tin của một phường hoặc xã** để hình dễ đọc. Màu tím ứng với đơn giá trung vị thấp, màu vàng ứng với đơn giá cao. Khi học, mô hình vẫn dùng tọa độ riêng của từng tin.

Bốn chấm khoanh tròn có tổng cộng 430 tin. Chương trình giữ toàn bộ các tin này để kiểm tra khả năng dự đoán ở địa bàn chưa học. Bảng bên phải ghi số tin và trung vị giá rao, theo nghìn đồng/m²/tháng.

Củ Chi, Cần Giờ và Tân Sơn Nhất mỗi nơi chỉ có **3 tin**. Cả 9 tin đều rơi vào tập học. Không có mẫu kiểm tra ngẫu nhiên ở ba địa bàn này để kết luận mức sai số.

## Hình 4 · Nội thất và đơn giá căn hộ có liên hệ thế nào?

![Đơn giá căn hộ ở năm mức nội thất trong từng vùng](../price/3_evaluation/figures/04_price_by_furnishing.png)

Chọn **1.000 căn hộ** vì đây là loại nhà duy nhất trong CSV có đủ năm mức nội thất ở cả ba vùng. Mỗi mức gồm 60 căn hộ trung tâm, 90 căn hộ vành đai và 50 căn hộ ngoại thành. Phòng trọ và nhà nguyên căn thiếu nhóm cao cấp.

Đọc các cột **cùng màu** từ trái sang phải. Ở vành đai, đơn giá trung vị tăng từ khoảng **155.000 đồng/m²/tháng** cho căn trống lên **189.000 đồng/m²/tháng** cho căn cao cấp. Các căn trong một vùng vẫn khác nhau về vị trí, diện tích và tiện ích. Chưa thể kết luận nâng nội thất sẽ làm giá một căn tăng đúng bằng mức chênh lệch ấy.

## Hình 5 · Random Forest có tốt hơn tra bảng?

![So sánh sai số của Random Forest và bảng tra](../price/3_evaluation/figures/05_ml_vs_baseline.png)

Cột xanh là mô hình, cột xám là bảng tra. **MAPE càng thấp càng tốt.** MAPE tính trung bình phần trăm sai lệch tuyệt đối so với giá rao từng tin.

- Trên **514 tin ngẫu nhiên**, mô hình lệch 10,3%, bảng tra lệch 11,4%. Mô hình tốt hơn 1,1 điểm phần trăm.
- Trên **430 tin ở địa bàn chưa học**, mô hình lệch 15,0%, bảng tra lệch 12,1%. Bảng tra tốt hơn 2,9 điểm phần trăm.

Bảng tra dùng trung vị cùng vùng và loại nhà nếu có dưới 5 tin cùng phường và loại nhà trong tập học. Bộ sinh dữ liệu mô phỏng cũng dùng vùng để đặt giá gốc. Đây là thông tin có lợi cho bảng tra, còn mô hình chỉ nhận tọa độ để nhận biết vị trí.

## Hình 6 · Mỗi tin lệch bao nhiêu tiền?

![Giá dự đoán và giá rao của 514 tin, kèm phần phóng to](../price/3_evaluation/figures/06_predicted_vs_actual.png)

Đọc giá rao ở trục ngang và giá dự đoán ở trục dọc. Chấm trên đường chéo là dự đoán đúng. Chấm phía trên đường chéo là dự đoán cao, phía dưới là dự đoán thấp.

Ô trái giữ đủ 514 tin, kể cả tin giá rao 130,75 triệu đồng/tháng. Ô phải phóng to phần từ 0 đến 30 triệu trên cả hai trục. Hai ô dùng chung dữ liệu. Căn hộ Bà Điểm trong [ví dụ](HUONG_DAN_TRAIN.md) nằm dưới đường chéo vì giá dự đoán khoảng 7,23 triệu trong khi giá rao là 8,15 triệu.

<a id="phan-bo"></a>

## Hình 7 · Bao nhiêu tin có mức lệch dưới 10%?

![Tỷ lệ tin theo năm khoảng sai số trên hai tập kiểm tra](../price/3_evaluation/figures/07_error_distribution.png)

Với mỗi tin, lấy độ chênh lệch tuyệt đối giữa giá dự đoán và giá rao, chia cho giá rao rồi nhân 100. Ví dụ, tin Bà Điểm lệch 11,33% nên thuộc khoảng từ 10% đến dưới 15%.

| Sai lệch từng tin | Kiểm tra ngẫu nhiên | Địa bàn chưa học |
|---|---:|---:|
| Dưới 5% | 157 | 107 |
| Từ 5% đến dưới 10% | 143 | 103 |
| Từ 10% đến dưới 15% | 109 | 76 |
| Từ 15% đến dưới 20% | 53 | 41 |
| Từ 20% trở lên | 52 | 103 |
| **Tổng** | **514** | **430** |

Cộng hai hàng đầu, ta được **300/514 tin (58,4%)** ở tập ngẫu nhiên và **210/430 tin (48,8%)** ở địa bàn chưa học. MAPE 10,3% ở hình 5 là trung bình mức lệch của cả 514 tin. Tỷ lệ 58,4% ở đây trả lời một câu hỏi khác, có bao nhiêu tin lệch dưới 10%.

Nhìn thêm cặp cột cuối. Tỷ lệ tin lệch từ 20% trở lên tăng từ **10,1%** lên **24,0%** ở địa bàn chưa học. Mỗi tin chỉ được đếm một lần, theo sai số trước khi làm tròn.

## Hình 8 · Mô hình dựa vào đâu để đoán đơn giá?

![Mức tăng sai số khi xáo trộn từng tiêu chí](../price/3_evaluation/figures/08_feature_importance.png)

Thử đổi vị trí giữa các tin, giữ nguyên ba tiêu chí còn lại rồi đo lại sai số. Ví dụ, căn ở Bà Điểm tạm nhận tọa độ của một căn ở trung tâm. Lặp 10 lần rồi lấy trung bình. Làm tương tự cho từng tiêu chí.

| Tiêu chí bị xáo trộn | MAPE tăng trung bình |
|---|---:|
| Vị trí | 43,75 điểm phần trăm |
| Loại nhà | 9,85 điểm phần trăm |
| Nội thất | 2,39 điểm phần trăm |
| Diện tích | 0,39 điểm phần trăm |

Khi vị trí bị xáo trộn, sai số từ khoảng 10,3% lên khoảng 54%. Con số 43,75 đo mức tăng sai số, không thể diễn giải thành tỷ trọng của vị trí trong giá thuê.

**Vì sao thanh diện tích ngắn?** Hình này đo sai số khi dự đoán giá **mỗi m²**. Để tính tiền thuê tháng, hệ thống còn nhân đơn giá với diện tích. Cùng đơn giá 100.000 đồng/m², nhà 50 m² có giá 5 triệu và nhà 80 m² có giá 8 triệu.

## Hình 9 · Mô hình dễ đoán sai ở đâu?

![Sai số theo loại nhà, vùng và bốn địa bàn giữ riêng](../price/3_evaluation/figures/09_error_by_group.png)

Số trong ngoặc là số tin được đánh giá. Thanh ngắn hơn có sai số thấp hơn.

- **Ba thanh đầu** chia 514 tin theo loại nhà. Phòng trọ có sai số cao nhất với 13,1%, so với 9,1% cho căn hộ và 8,8% cho nhà nguyên căn.
- **Ba thanh giữa** chia lại cùng 514 tin theo vùng. MAPE dao động từ 10,1% đến 10,5%. Không cộng số tin hai phần này.
- **Bốn thanh cuối** là 430 tin giữ riêng. Cầu Kiệu lệch 9,6%, Hiệp Bình 12,0%, Tân Thuận 13,5% và Nhà Bè 25,0%. Mức chung 15,0% được tính trên từng tin nên không phản ánh đầy đủ rủi ro ở từng địa bàn.

<a id="quy-trinh"></a>

## Hình 10 · Dữ liệu đi từ đâu đến đâu?

![Quy trình tách dữ liệu, lọc tập học, đánh giá và lưu mô hình](../price/3_evaluation/figures/10_training_pipeline.png)

1. Từ 3.000 tin, tách hẳn 430 tin thuộc bốn phường, xã. Chia 2.570 tin còn lại theo tỷ lệ 80/20 thành 2.056 tin để học và 514 tin để kiểm tra ngẫu nhiên.
2. Chỉ lọc giá trên nhánh 2.056 tin. Loại 23 tin có đơn giá bất thường, dùng 2.033 tin còn lại để học Random Forest và lập bảng tra trung vị.
3. Đo sai số của hai cách dự đoán trên từng tập kiểm tra. Cả hai tập giữ nguyên giá rao, kể cả các tin bất thường. Lưu đúng mô hình vừa đánh giá vào thư mục lab.

[Đọc chi tiết cách huấn luyện](HUONG_DAN_TRAIN.md) · [Xem kết quả tính toán trong notebook](../price/3_evaluation/evaluate.ipynb)

## Phạm vi kết luận

Hai tập đánh giá đã được dùng để so sánh các cấu hình. Muốn kiểm chứng trên thị trường cần thu thập thêm dữ liệu thực, giữ một tập độc lập và đo lại theo địa bàn. Thử nghiệm này chưa xác định được ngưỡng tối thiểu để hỗ trợ phường mới hoặc tỉnh mới.

[CSV nguồn](../price/data/listings.csv) · [Huấn luyện](../price/2_model/train.py) · [Notebook và kết quả](../price/3_evaluation/evaluate.ipynb)

Trong MVP, hệ thống đặt quy tắc tối thiểu 10 mẫu học cùng loại nhà tại cùng phường/xã. Có 24 địa bàn đạt điều kiện cho ít nhất một loại nhà. Xem [ví dụ khi hiện và ẩn giá](HUONG_DAN_TRAIN.md#khi-nào-homespace-hiện-giá).
