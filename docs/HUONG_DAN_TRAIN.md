# Từ hai căn hộ 65 m² đến một mức giá gợi ý

Mở [listings.csv](../price/data/listings.csv), tìm hai mã bắt đầu bằng `26b3ba14` và `56796bc5`. Đây là hai tin mô phỏng ở Bà Điểm.

| Thông tin | Căn A dùng để học | Căn B dùng để kiểm tra |
|---|---|---|
| Loại nhà | Căn hộ | Căn hộ |
| Vị trí (vĩ độ, kinh độ) | 10.8390016, 106.6003178 | 10.8384257, 106.6000221 |
| Diện tích | 65 m² | 65 m² |
| Nội thất | Một phần | Đầy đủ |
| Giá rao mỗi tháng | 7.700.000 đồng | 8.150.000 đồng |

**Câu hỏi cần trả lời** là nếu giấu giá căn B, mô hình đoán được bao nhiêu từ những căn đã học?

## 1. Chia dữ liệu trước khi học

![Sơ đồ huấn luyện và hai tập đánh giá](../price/3_evaluation/figures/10_training_pipeline.png)

1. Tách 430 tin ở Hiệp Bình, Tân Thuận, Nhà Bè và Cầu Kiệu để thử khả năng dự đoán ở địa bàn chưa học.
2. Chia ngẫu nhiên 2.570 tin còn lại theo tỷ lệ 80/20. Căn A thuộc 2.056 tin để học. Căn B thuộc 514 tin kiểm tra. Dùng `random_state=42` để chia lại giống nhau khi CSV giữ nguyên thứ tự.
3. Chỉ trong 2.056 tin để học, tính đơn giá bằng giá rao chia diện tích. Xếp các tin cùng vùng và cùng loại nhà theo đơn giá để tìm mức ở giữa, gọi là trung vị. Giữ các tin có đơn giá trên 0,55 lần và dưới 1,7 lần trung vị. Hai ngưỡng này là quy tắc lọc của dự án.

Chương trình loại 23 tin, còn **2.033 tin để học**. Cả hai tập kiểm tra giữ nguyên, kể cả tin giá bất thường. Giá căn B không ảnh hưởng đến ngưỡng lọc.

## 2. Tách thông tin đầu vào và đáp án

[Hàm featurize](../price/2_model/features.py) chuyển bốn tiêu chí thành bảy cột số. Dòng đầu là căn A, dòng thứ hai là căn B.

| Diện tích | Vĩ độ | Kinh độ | Nội thất | Trọ | Căn hộ | Nhà nguyên căn |
|---:|---:|---:|---:|---:|---:|---:|
| 65 | 10.8390016 | 106.6003178 | 2 | 0 | 1 | 0 |
| 65 | 10.8384257 | 106.6000221 | 3 | 0 | 1 | 0 |

Nội thất có thứ tự từ 0 đến 4, lần lượt là trống, cơ bản, một phần, đầy đủ, cao cấp. Ba cột cuối cho biết tin thuộc loại nào. Chỉ một cột bằng 1.

**Giá rao là đáp án.** Căn A có đơn giá 7.700.000 ÷ 65 ≈ 118.462 đồng/m²/tháng. Mô hình học logarit tự nhiên của đơn giá để thu hẹp chênh lệch giữa các số lớn và nhỏ. Sau khi dự đoán, hàm `exp` đổi kết quả về đồng/m².

## 3. Một cây học thế nào?

Hãy tưởng tượng cây chia các tin thành hai nhóm bằng một câu hỏi có hoặc không. Cây thử nhiều cột và nhiều ngưỡng. Nó chọn cách chia làm tổng bình phương độ lệch của các đáp án so với trung bình từng nhóm nhỏ nhất trong các cách đã thử.

Ví dụ khi đưa căn B qua **cây đầu tiên** của mô hình đã lưu, ba câu hỏi đầu là

1. Kinh độ có nhỏ hơn hoặc bằng khoảng 106,64095 không? Có.
2. Cột nhà nguyên căn có nhỏ hơn hoặc bằng 0,5 không? Có vì giá trị là 0.
3. Cột phòng trọ có nhỏ hơn hoặc bằng 0,5 không? Có vì giá trị là 0.

Đi tiếp tới nhóm cuối, cây trả về trung bình các đáp án đã học trong nhóm. Mỗi nhóm cuối có ít nhất hai mẫu. Cây tự tìm ra các ngưỡng này khi học.

**Random Forest** lặp lại quá trình với 200 cây. Mỗi cây học từ một mẫu rút ngẫu nhiên có hoàn lại từ tập học. Mô hình lấy trung bình 200 dự đoán trên thang log rồi đổi về đơn giá.

## 4. Mở đáp án của căn B

| Bước | Kết quả |
|---|---:|
| Đơn giá mô hình dự đoán | 111.182,22 đồng/m² |
| Nhân với 65 m² | 7.226.844 đồng/tháng |
| Giá rao đã giữ lại | 8.150.000 đồng/tháng |
| Chênh lệch tuyệt đối | 923.156 đồng/tháng |
| Chia chênh lệch cho giá rao | 11,33% |

Đơn giá trong bảng được làm tròn để dễ đọc. Chương trình dùng đủ chữ số khi nhân với diện tích. Tin B nằm dưới đường chéo ở hình 6.

## 5. Đo trên nhiều căn và so sánh

Nếu chỉ tra bảng, ta dùng trung vị đơn giá của các tin cùng phường và loại nhà trong tập học. Khi có dưới 5 tin, ta dùng trung vị của cùng vùng và loại nhà. Với căn B, bảng tra dùng 27 căn hộ Bà Điểm và dự đoán khoảng 6,96 triệu đồng/tháng.

| Tập đánh giá | Phương pháp | Sai lệch trung bình (MAE) | Sai lệch phần trăm trung bình (MAPE) | R² |
|---|---|---:|---:|---:|
| 514 tin ngẫu nhiên | Random Forest | 1.408.255 đ | **10,3%** | 0,916 |
| 514 tin ngẫu nhiên | Bảng tra | 1.552.789 đ | 11,4% | 0,913 |
| 430 tin ở địa bàn mới | Random Forest | 1.867.725 đ | 15,0% | 0,928 |
| 430 tin ở địa bàn mới | Bảng tra | 1.629.987 đ | **12,1%** | 0,929 |

MAE và MAPE càng thấp càng tốt. R² cho biết mô hình giải thích được bao nhiêu biến thiên của giá rao trên từng tập. R² bằng 0,916 không có nghĩa là đoán đúng 91,6% số căn.

## 6. Chạy lại trong lab

Trong thư mục `hs-machine-learning` dùng CSV hiện có và chạy lần lượt

```powershell
uv run python price/2_model/train.py
uv run jupyter nbconvert --to notebook --execute --inplace price/3_evaluation/evaluate.ipynb
uv run pytest -q
```

[train.py](../price/2_model/train.py) lưu 200 cây vừa đánh giá vào `price/artifacts/price_model.pkl` và ghi điểm vào `price/artifacts/metrics.json`. Các giá trị mặc định, giới hạn diện tích, tọa độ trung bình và số mẫu từng loại nhà theo phường chỉ lấy từ 2.033 tin học. [Notebook](../price/3_evaluation/evaluate.ipynb) nạp lại mô hình và kiểm tra điểm trước khi vẽ.

Để thử nghiệm với CSV đang có, dừng ở đây. Khi muốn cập nhật AI Service, dùng `make publish` để kiểm tra điểm và chạy kiểm thử trước khi đưa tệp mô hình vào bản phát hành. `make train` còn xuất lại CSV từ Core nên chỉ dùng khi muốn thay tập dữ liệu.

## Khi nào HomeSpace hiện giá?

1. Khi đăng tin, hệ thống dùng tọa độ của địa chỉ. Trên trang chủ, vì khách chỉ chọn phường/xã nên hệ thống dùng tọa độ trung bình của các mẫu học ở đó.
2. Mã phường chỉ dùng để kiểm tra số mẫu. Cần ít nhất **10 mẫu học cùng loại nhà trong phường**. Chẳng hạn, Bến Thành có 22 mẫu phòng trọ, còn Củ Chi có 0. Ngưỡng 10 là quy tắc MVP do dự án chọn, chưa được kiểm chứng trên giá thị trường.
3. Với mỗi loại nhà, hệ thống tra giới hạn diện tích và các mức nội thất từng xuất hiện trong toàn bộ tập học của loại đó. Mẫu hiện tại có phòng trọ 16–38 m², căn hộ 32–118 m² và nhà nguyên căn 75–325 m². Chỉ căn hộ có mẫu nội thất cao cấp.
4. Ví dụ ở Bến Thành, phòng trọ 25 m² nội thất cơ bản có thể nhận gợi ý. Đổi sang nội thất cao cấp thì hệ thống ẩn giá. Chủ nhà vẫn nhập giá và gửi tin như thường. Giá theo người hoặc theo m² cũng không có gợi ý.

Mô hình dùng 4 tiêu chí. Mã phường và đơn vị tính chỉ quyết định có nên đưa ra dự đoán. Số phòng ngủ, phòng tắm và tiện ích vẫn dùng cho mô tả hoặc tìm kiếm.
