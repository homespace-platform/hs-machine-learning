# HomeSpace huấn luyện mô hình gợi ý giá thuê như thế nào?

HomeSpace dùng các tin đã có giá để học cách ước tính giá thuê cho một tin mới. Mỗi tin cũ là một bài tập có đáp án. Diện tích, vị trí, loại nhà, nội thất và tiện ích là **đầu vào**. Giá niêm yết là **đáp án để học**. Khi có tin mới, mô hình nhận các đặc điểm đó và trả về giá thuê tham khảo theo tháng. Đây là **học có giám sát**, với bài toán **hồi quy** vì kết quả là một con số.

```mermaid
flowchart TD
    A["Tin đã đăng trong Core DB"] --> B["Xuất CSV và lọc giá bất thường"]
    B --> C["Giữ riêng toàn bộ tin của 4 phường"]
    C --> D["Chia các tin còn lại thành 80% học và 20% kiểm thử"]
    D --> E["Huấn luyện Random Forest và lập bảng giá trung vị"]
    E --> F["So sai số trên tin kiểm thử và 4 phường giữ riêng"]
    F --> G["Huấn luyện lại trên toàn bộ tin ngoài 4 phường"]
    G --> H["Lưu mô hình và copy sang AI service nếu đạt ngưỡng"]
```

## 1. Mô hình học từ đâu?

`make data` đọc từ PostgreSQL của Core và xuất `price/data/listings.csv`. Truy vấn lấy tin đang hoạt động, đã đăng, thuộc nhóm phòng trọ, căn hộ hoặc nhà, có giá theo tháng và diện tích dương. Mỗi dòng gồm giá niêm yết và các đặc điểm của một tin. Trước khi chia tập, mã lọc các tin có giá mỗi m² nằm ngoài khoảng chấp nhận được, dựa trên trung vị của các tin cùng vùng và cùng loại nhà. [Truy vấn xuất dữ liệu](../price/1_prepare_data/export_listings.psql) · [Mã lọc dữ liệu](../price/2_model/train.py)

Repo còn có bộ sinh khoảng 3.000 tin mô phỏng và các file SQL để nạp tin mẫu vào DB local. Giá mẫu được tạo từ dải giá giả định theo vùng và loại nhà, rồi điều chỉnh theo diện tích, nội thất, tiện ích, khoảng cách tới trung tâm và nhiễu ngẫu nhiên. Vì vậy, **mô hình học trên dữ liệu mô phỏng chủ yếu học lại quy luật đã dùng để tạo giá mẫu**. Một điểm số tốt ở đây cho biết pipeline hoạt động trên bộ mẫu. Độ chính xác trên thị trường cần được đo bằng tin thật, và giá niêm yết vẫn có thể khác giá ký hợp đồng. [Bộ sinh tin mẫu](../price/1_prepare_data/generate.py) · [Bộ sinh SQL](../price/1_prepare_data/prepare_listings_sql.py) · [Dải giá giả định](../price/0_market/price_bands.csv)

## 2. Random Forest học gì từ một căn hộ?

Giả sử một căn hộ rộng **60 m²**, có nội thất đầy đủ và được đăng giá **12 triệu đồng/tháng**. Mã biến các đặc điểm thành số để đưa vào mô hình, chẳng hạn nội thất đầy đủ thành `3` và có thang máy thành `1`. Vị trí được biểu diễn bằng vĩ độ, kinh độ và khoảng cách tới trung tâm. Tên phường dùng để chia tập kiểm thử và tra bảng giá, còn rừng cây nhận các đặc trưng vị trí dạng số. [Mã chuyển đổi đặc trưng](../price/2_model/features.py)

1. **Tính đáp án để học.** Chia `12.000.000 / 60` được `200.000 đ/m²/tháng`. Mô hình học `log(200.000)`. Dùng giá mỗi m² giúp mô hình tập trung vào đơn giá, trong khi diện tích vẫn là một đặc trưng đầu vào. Log nén chênh lệch giữa các mức đơn giá.
2. **Huấn luyện 200 cây quyết định.** Mỗi cây học trên một mẫu rút ngẫu nhiên từ tập huấn luyện. Cây thử các câu hỏi kiểu “Căn này cách trung tâm dưới 5 km?” hoặc “Nội thất ở mức 3 trở lên?” để chia tin thành các nhóm có đáp án gần nhau. Các ngưỡng trên chỉ là ví dụ. Cây tự chọn ngưỡng từ dữ liệu.
3. **Dự đoán một tin mới.** Cả 200 cây đưa ra dự đoán trên thang log. Mô hình lấy trung bình, dùng `exp()` để đổi về đồng/m²/tháng rồi nhân với diện tích. Ví dụ, nếu một căn 60 m² có đơn giá dự đoán là `180.000 đ/m²/tháng`, giá gợi ý là **10,8 triệu đồng/tháng**. [Mã huấn luyện và dự đoán](../price/2_model/train.py)

## 3. Đo xem mô hình có học được gì hữu ích

Repo có hai tập kiểm thử. Tập thứ nhất gồm **20% số tin được lấy ngẫu nhiên** sau khi đã giữ riêng bốn phường. Tập thứ hai gồm **toàn bộ tin của bốn phường đó** để đo khả năng dự đoán ở khu vực mà rừng cây chưa được huấn luyện. Cách đối chứng (*baseline*) tra trung vị giá mỗi m² từ tập huấn luyện theo **phường + loại nhà**. Nếu nhóm có dưới 5 tin hoặc chưa xuất hiện, nó tra theo **vùng + loại nhà**. Sau khi chấm điểm, repo huấn luyện lại mô hình để lưu bằng toàn bộ phần còn lại, gồm cả 20% tin kiểm thử ngẫu nhiên. Bốn phường giữ riêng vẫn nằm ngoài lần huấn luyện cuối. [Mã chia dữ liệu và chấm điểm](../price/2_model/train.py)

| Chỉ số | Cách đọc |
| --- | --- |
| **MAE** | Chênh lệch tuyệt đối trung bình tính bằng đồng/tháng. |
| **MAPE** | Chênh lệch tuyệt đối trung bình tính theo phần trăm giá niêm yết của từng tin. Giá 12 triệu và dự đoán 10,8 triệu cho sai số 10% ở tin đó. |
| **R²** | Mức độ dự đoán giải thích biến động của giá so với cách đoán cùng một giá trung bình cho mọi tin. Càng gần 1 càng tốt. |

Trong kết quả lưu sẵn ở `price/artifacts/metrics.json` trên workspace, mô hình có MAPE **9,7%** ở tập tin kiểm thử ngẫu nhiên, so với **10,5%** của bảng tra. Ở bốn phường giữ riêng, mô hình có MAPE **21,6%**, còn bảng tra là **11,3%**. Lần đo này cho thấy kết quả ở các khu vực đã có dữ liệu có thể tốt hơn hẳn khả năng dự đoán ở phường mới. Các số trên là kết quả của một lần đánh giá, với quy tắc lọc giá áp dụng trước khi chia tập. [Biểu đồ so sánh](../price/3_evaluation/figures/04_ml_vs_baseline.png)

## 4. HomeSpace dùng kết quả ra sao?

Mã huấn luyện lưu mô hình vào `price_model.pkl` và điểm số vào `metrics.json`. Để xuất bản, MAPE của mô hình phải bằng hoặc thấp hơn bảng tra và R² phải lớn hơn `0,8`, cả hai đều được đo trên **tập kiểm thử ngẫu nhiên**. Điểm của bốn phường giữ riêng được báo cáo để đọc thêm. Khi đạt ngưỡng, script copy `.pkl` sang `hs-ai-service` và chạy kiểm thử của dịch vụ. Nếu kiểm thử lỗi và có bản cũ, script khôi phục bản cũ. [Mã xuất bản](../price/2_model/publish_model.py)

Khi người dùng yêu cầu gợi ý giá, `hs-ai-service` nạp mô hình đã lưu và chỉ thực hiện **dự đoán**. Để tính dải giá thấp–cao, API giảm và tăng giá ước tính theo tỷ lệ MAPE chung trên tập kiểm thử, rồi làm tròn. Hãy đọc dải này như một biên tham khảo dựa trên sai số trung bình, với khả năng sai lệch cao hơn ở khu vực ít dữ liệu. Cách chạy lại từng bước có trong [hướng dẫn huấn luyện](HUONG_DAN_TRAIN.md).

## 5. Cách đọc 7 biểu đồ sau khi chạy

Bắt đầu từ **hình 04** để biết mô hình có dự đoán tốt hơn bảng tra giá hay không. **Hình 05 và 07** giúp tìm các tin và nhóm có sai số lớn. **Hình 06** cho biết mô hình dựa vào thông tin nào. Ba hình đầu mô tả giá trong dữ liệu đầu vào.

1. **Giá mỗi m² theo vùng.** Mỗi ô lớn là một loại nhà. Trong mỗi hộp, đường ngang ở giữa là trung vị và thân hộp chứa 50% số tin ở giữa. Các vòng tròn ngoài râu hộp là những tin có đơn giá cách xa phần lớn nhóm theo quy tắc của biểu đồ hộp. Chẳng hạn, ở ô phòng trọ, trung vị vùng trung tâm khoảng **240.000 đ/m²/tháng**, so với khoảng **90.000 đ/m²/tháng** ở vùng ngoài. Mỗi ô có thang dọc riêng, nên đọc số trên trục khi so giữa các loại nhà. [Hình 01](../price/3_evaluation/figures/01_price_by_zone.png)
2. **Tổng giá thuê phòng trọ theo diện tích.** Mỗi chấm là một tin phòng trọ. Trục ngang là m², trục dọc là triệu đồng/tháng. Chọn một diện tích, chẳng hạn **25 m²**, rồi nhìn thẳng lên để so giá giữa các màu. Các chấm đỏ của vùng trung tâm thường cao hơn chấm xanh của vùng ngoài tại cùng diện tích. [Hình 02](../price/3_evaluation/figures/02_price_by_area.png)
3. **Đơn giá theo vị trí.** Mỗi chấm nằm tại tọa độ của một tin. Trục ngang là kinh độ, trục dọc là vĩ độ. Màu đỏ hoặc cam biểu thị đơn giá cao hơn màu xanh. Thang màu dùng log để nén chênh lệch, nên dùng màu để so tương đối. Cụm đỏ cam ở giữa là nơi các tin có đơn giá cao tập trung trong bộ dữ liệu này. [Hình 03](../price/3_evaluation/figures/03_price_map.png)
4. **Random Forest so với bảng tra giá.** Cột xanh là mô hình, cột xám là bảng tra trung vị. Cột càng thấp thì sai số phần trăm trung bình (MAPE) càng nhỏ. Với tin được chừa ra để kiểm thử, mô hình nhỉnh hơn (**9,7% so với 10,5%**). Với bốn phường được chừa nguyên, bảng tra tốt hơn rõ rệt (**11,3% so với 21,6%**). Đây là dấu hiệu mô hình trong lần đo này khó áp dụng sang phường mới. [Hình 04](../price/3_evaluation/figures/04_ml_vs_baseline.png)
5. **Giá dự đoán so với giá đăng.** Đọc một chấm theo cặp **(giá đăng, giá dự đoán)**, cả hai tính bằng triệu đồng/tháng. Đường đỏ là chỗ hai giá bằng nhau. Chấm nằm phía trên đường đỏ là dự đoán cao hơn giá đăng, chấm nằm phía dưới là thấp hơn. Ví dụ, chấm ở `(30, 35)` sẽ tương ứng với một tin đăng 30 triệu mà mô hình đoán 35 triệu, lệch 5 triệu. Khoảng lệch đọc theo chiều dọc. [Hình 05](../price/3_evaluation/figures/05_predicted_vs_actual.png)
6. **Thông tin nào mô hình dựa vào nhiều nhất?** Notebook tráo các giá trị của từng nhóm đặc trưng giữa các tin, giữ nguyên giá đăng, rồi đo sai số tăng bao nhiêu. Khi tráo vị trí, MAPE tăng **46,1 điểm phần trăm**, từ khoảng **9,7% lên 55,8%**. Kết quả cho thấy mô hình phụ thuộc mạnh vào vị trí trên tập này. Với diện tích, phép thử chỉ tráo diện tích đầu vào của rừng cây. Phép nhân cuối để tính tổng tiền thuê vẫn dùng diện tích gốc của từng tin. [Hình 06](../price/3_evaluation/figures/06_feature_importance.png)
7. **Nhóm nào mô hình hay đoán lệch?** Đường đỏ ngang là MAPE chung **9,7%**. Cột trên đường đỏ có sai số cao hơn mức chung. Chữ `n` là số tin dùng để đo cột đó. Ví dụ, phòng trọ có sai số **10,8% trên 177 tin**. Nhóm phường có tối đa 10 tin huấn luyện hiện **36,9%**, nhưng `n=1` nghĩa là con số này đến từ đúng một tin kiểm thử, quá ít để kết luận cho cả nhóm. [Hình 07](../price/3_evaluation/figures/07_error_by_group.png)
