# Hiểu mô hình gợi ý giá thuê của HomeSpace

HomeSpace dùng giá niêm yết và đặc điểm của những tin đã đăng để **gợi ý giá thuê theo tháng** cho một chỗ ở mới. Mô hình học đơn giá mỗi m² từ vị trí, loại nhà, diện tích, nội thất và tiện ích. Khi dự đoán, hệ thống nhân đơn giá với diện tích rồi trả về tổng tiền thuê tham khảo.

**Nếu chỉ có thời gian chuẩn bị một phần để trình bày**, hãy đọc mục 3 để hiểu mô hình học ra sao, mục 4 để giải thích hai bài kiểm tra, rồi tập nói theo mục 8. Các mục còn lại giúp bạn lần theo dữ liệu, đọc biểu đồ và tự chạy từng bước.

## 1. Bài toán và luồng hoạt động

Giả sử bạn chuẩn bị đăng một căn hộ 60 m². Bạn đã biết vị trí, số phòng, tình trạng nội thất và tiện ích. Câu hỏi của HomeSpace là **“Những căn có đặc điểm như thế này thường được đăng cho thuê ở mức nào?”**. Đầu ra là một con số nên đây là bài toán **hồi quy**. Hệ thống học từ các tin đã có đáp án là giá niêm yết nên đây là **học có giám sát**.

| Việc hệ thống làm | Có dữ liệu gì? | Kết quả |
| --- | --- | --- |
| **Huấn luyện** (*fit*) | Nhiều tin có đặc điểm và giá niêm yết. | Các cây quyết định đã học cách ước tính đơn giá. |
| **Đánh giá** (*evaluate*) | Các tin giữ riêng có giá niêm yết đã biết. | Dự đoán bằng mô hình và bảng tra, rồi đối chiếu với giá đăng để tính sai số. |
| **Phục vụ dự đoán** (*inference*) | Đặc điểm của một tin mới hoặc một căn điển hình do người dùng chọn. | Đơn giá mỗi m², tổng giá tháng và dải giá tham khảo. |

```mermaid
flowchart TD
    A["Core PostgreSQL"] --> B["Xuất CSV và lọc dữ liệu"]
    B --> C["Chia tập học và hai tập kiểm thử"]
    C --> D["Huấn luyện Random Forest và lập bảng tra"]
    D --> E["Chấm sai số trên hai tập kiểm thử"]
    E --> F["Huấn luyện bản cuối, lưu mô hình và báo cáo"]
    F --> G["Qua ngưỡng xuất bản và kiểm thử của AI service"]
    G --> H["AI service nạp mô hình đã lưu"]
    I["Website gửi thông tin chỗ ở"] --> H
    H --> J["Trả giá thuê tham khảo"]
```

Giá niêm yết là mức chủ nhà đưa lên tin. Giá người thuê và chủ nhà chốt trong hợp đồng có thể khác. Vì vậy khi trình bày, gọi đầu ra là **gợi ý giá đăng thuê** hoặc **giá thuê tham khảo**.

## 2. Từ PostgreSQL đến một dòng dữ liệu học

### Tin nào được đưa vào CSV?

`make data` gọi PostgreSQL trong container Docker, mặc định là `hs-postgres` với DB `homespace_core`. Truy vấn ghép bảng tin đăng, địa chỉ, bảng chi tiết theo loại nhà và dữ liệu tiện ích. Nó lấy các tin đang hoạt động, trạng thái `PUBLISHED`, thuộc nhóm phòng trọ, căn hộ hoặc nhà. Nó giữ tin dùng đơn vị `MONTH` hoặc `ROOM_MONTH` có giá và diện tích dương. Kết quả được ghi vào `price/data/listings.csv`. Đây là ảnh chụp các tin đủ điều kiện tại thời điểm xuất dữ liệu. [Truy vấn PostgreSQL](../price/1_prepare_data/export_listings.psql) · [Makefile](../Makefile)

Một dòng chứa giá đăng, diện tích, tọa độ, mã phường, loại nhà và các đặc điểm liên quan. Repo dùng ba vùng `central`, `ring` và `outer` để lọc giá, lập bảng tra và báo cáo sai số. Khi CSV xuất từ DB thiếu cột `zone`, mã tra vùng theo mã phường trong `wards.csv`. Mã phường chưa có trong bảng được gán `ring`. Khoảng cách tới trung tâm là khoảng cách xấp xỉ từ tọa độ tới điểm tham chiếu Chợ Bến Thành, tính theo km. [Bảng mã phường](../price/0_market/wards.csv) · [Mã đọc CSV](../price/2_model/train.py)

### Vì sao có bước lọc giá?

Giá thuê theo tháng của căn 25 m² và căn 100 m² khó so trực tiếp. Mã chia giá cho diện tích trước, rồi lấy **trung vị** đơn giá của từng nhóm cùng vùng và loại nhà. Trung vị là giá nằm giữa khi xếp các giá theo thứ tự. Mã giữ đơn giá lớn hơn **55%** và nhỏ hơn **170%** trung vị của nhóm.

Ví dụ, nếu trung vị của căn hộ vùng trung tâm là 200.000 đ/m²/tháng thì khoảng chấp nhận nằm giữa 110.000 và 340.000 đ/m²/tháng. Một tin 500.000 đ/m² bị lọc khỏi lần học và lần chấm này. Tin đặc biệt vẫn có thể có giá hợp lý ngoài khoảng đó, nên kết quả đánh giá phản ánh chủ yếu các tin còn lại sau khi lọc. [Hàm `clean()`](../price/2_model/train.py)

### Tin thật và tin mô phỏng đi vào cùng đường xử lý

Repo có bộ sinh CSV mô phỏng và ba file seed SQL cho DB local. Các bộ sinh dùng dải giá giả định theo vùng và loại nhà, rồi điều chỉnh theo diện tích, nội thất, tiện ích, đặc điểm riêng, khoảng cách và nhiễu ngẫu nhiên. Ví dụ, nếu công thức tạo mẫu thường cho vùng trung tâm đơn giá cao hơn, mô hình thấy quy luật đó lặp lại khi học. [Bộ sinh CSV](../price/1_prepare_data/generate.py) · [Bộ sinh seed SQL](../price/1_prepare_data/prepare_listings_sql.py) · [Dải giá giả định](../price/0_market/price_bands.csv)

`make data` xuất các tin đủ điều kiện trong DB. Nếu DB trộn tin seed với tin thật, hai loại có thể cùng xuất hiện trong CSV. Giá trị `data_note = "simulated"` hiện là nhãn cố định trong mã. Muốn biết một lần chạy dùng dữ liệu gì, hãy kiểm tra DB và CSV của lần đó. **Trong CSV dùng để minh họa ở tài liệu này, cả 3.000 ID tin đều trùng với ID sinh từ ba file seed SQL.** Với dữ liệu mô phỏng, bài kiểm tra cho thấy hệ thống học lại được bao nhiêu quy luật của mẫu. Muốn báo cáo độ chính xác với tin đăng ngoài thực tế, cần chấm trên một tập tin thật được giữ riêng. [Nhãn dữ liệu](../price/2_model/defaults.py) · [Hướng dẫn huấn luyện](HUONG_DAN_TRAIN.md)

## 3. Mô hình học gì từ một căn hộ 60 m²?

### Bước 1 · Biến đặc điểm của căn hộ thành số

Giả sử có tin căn hộ **60 m²**, hai phòng ngủ, nội thất đầy đủ, có thang máy và máy lạnh, đăng giá **12 triệu đồng/tháng**. Đây là ví dụ minh họa. Hàm `featurize()` chuyển mỗi dòng thành **28 đặc trưng dạng số**. Ký hiệu thường gặp là **X** cho bảng các đặc trưng và **y** cho danh sách đáp án.

| Thông tin trên tin | Ví dụ số đưa vào X |
| --- | --- |
| Diện tích, số phòng ngủ | `area_m2 = 60`, `bedroom_count = 2` |
| Loại nhà là căn hộ | `cat_ROOM = 0`, `cat_APARTMENT = 1`, `cat_HOUSE = 0` |
| Nội thất đầy đủ | `furnishing_level = 3` trên thang từ 0 đến 4 |
| Thang máy và máy lạnh | `amenity_count = 2`, `has_elevator = 1`, `has_air_conditioner = 1` nếu đây là hai tiện ích duy nhất |
| Vị trí | `lat`, `lon` và `dist_center_km` |
| Trường số riêng của nhà nguyên căn bị trống | Ví dụ `land_area_m2 = 0` sau khi chuyển đổi |

Tên phường dùng để giữ riêng dữ liệu theo địa bàn và để tra trung vị. Các cây dùng tọa độ và khoảng cách. Nhờ vậy chúng có thể nhận tọa độ ở một phường chưa gặp, nhưng chất lượng dự đoán ở đó cần được chấm riêng. [Danh sách đặc trưng và quy tắc chuyển đổi](../price/2_model/features.py)

### Bước 2 · Tạo đáp án y

```text
Giá đăng tháng        = 12.000.000 đ
Diện tích             = 60 m²
Đơn giá               = 12.000.000 / 60 = 200.000 đ/m²/tháng
Đáp án đưa vào cây    = log(200.000) ≈ 12,206
```

Chia theo m² giúp tách quy mô căn nhà khỏi đơn giá. Hai căn 30 m² và 60 m² có thể cùng đơn giá 200.000 đ/m² dù tổng giá lần lượt là 6 và 12 triệu. Diện tích vẫn nằm trong X để cây học rằng đơn giá mỗi m² đôi khi cũng thay đổi theo quy mô căn. Log tự nhiên nén khoảng cách giữa các giá trị. Sau khi dự đoán, `exp()` đảo phép log để trả về đơn vị tiền thật. [Hàm `fit()` và công thức dự đoán](../price/2_model/train.py)

### Bước 3 · Một cây tìm cách chia các tin thành nhóm

Ở mỗi nút, cây thử chia dữ liệu bằng một câu hỏi so sánh một đặc trưng với một ngưỡng. Ví dụ, nó thử chia theo khoảng cách 5 km hoặc theo diện tích 40 m². Nó chọn cách chia làm đáp án log đơn giá trong các nhóm con đồng đều hơn, theo tiêu chí sai số bình phương. Nó lặp lại việc này trong các nhóm con. Nhóm cuối gọi là **lá**. Mỗi lá lưu một giá trị dự đoán, là trung bình đáp án log đơn giá của các mẫu rơi vào lá đó.

```mermaid
flowchart TD
    A["Cách Chợ Bến Thành tối đa 5 km?"]
    A -->|Có| B["Nội thất mức 3 trở lên?"]
    A -->|Không| C["Lá dự đoán C"]
    B -->|Có| D["Lá dự đoán A"]
    B -->|Không| E["Lá dự đoán B"]
```

Đây là cây minh họa. Các ngưỡng trong bản huấn luyện được chọn từ dữ liệu. Repo đặt `min_samples_leaf=2` để hạn chế cây tạo lá cho một mẫu đơn lẻ. Khi dự đoán, đặc điểm của căn hộ đưa nó đi xuống một nhánh đến một lá. Dữ liệu giá của tin mới có thể chưa tồn tại tại thời điểm đó.

### Bước 4 · Random Forest lấy ý kiến của 200 cây

Một cây có thể bị ảnh hưởng mạnh bởi các tin đặc biệt. Random Forest huấn luyện **200 cây**, mỗi cây trên một mẫu rút ngẫu nhiên có hoàn lại từ tập học. “Có hoàn lại” nghĩa là một tin có thể được rút nhiều lần cho một cây, và một số tin có thể vắng mặt trong mẫu của cây đó. Các cây vì thế có thể học cách chia khác nhau. Khi dự đoán, rừng lấy **trung bình các dự đoán trên thang log** của tất cả cây, rồi mới đổi về đơn giá. `random_state=42` giúp lặp lại cách chia dữ liệu và cách rút mẫu trong cùng điều kiện. [Cấu hình Random Forest](../price/2_model/train.py)

```text
Căn mới 60 m² → 28 đặc trưng → dự đoán log đơn giá qua 200 cây
→ lấy trung bình trên thang log → exp() ≈ 180.000 đ/m²/tháng
→ 180.000 × 60 = 10.800.000 đ/tháng
```

180.000 đ/m² là đầu ra giả định để minh họa cách tính. Đối với một lần dự đoán thật, chính các cây trong file mô hình quyết định con số. Mô hình có thể học mối liên hệ giữa các đặc điểm và giá trong dữ liệu. Mức giá tăng do một thay đổi ngoài thực tế còn phụ thuộc các yếu tố khác.

## 4. Hai bài kiểm tra và ý nghĩa của việc giữ riêng bốn phường

Nếu mô hình được học và chấm trên những tin giống hệt nhau, điểm số sẽ khó nói lên khả năng dự đoán cho tin mới. Repo chừa riêng dữ liệu để kiểm tra hai tình huống. Sơ đồ dưới dùng số đã đối chiếu từ CSV và kết quả lưu trong workspace.

```mermaid
flowchart TD
    A["3.000 tin trong CSV"] --> B["2.967 tin sau khi lọc"]
    B --> C["424 tin thuộc 4 phường"]
    B --> D["2.543 tin ở các phường còn lại"]
    D --> E["2.034 tin dùng để fit Random Forest và lập bảng tra"]
    D --> F["509 tin chừa để kiểm thử ngẫu nhiên"]
    E --> G["Chấm trên 509 tin để đo khả năng dự đoán tin mới"]
    F --> G
    E --> H["Chấm trên 424 tin để đo khả năng áp dụng sang phường mới"]
    C --> H
```

1. **Tách phường trước.** Bộ dữ liệu này giữ **109 tin Hiệp Bình, 109 tin Tân Thuận, 106 tin Nhà Bè và 100 tin Cầu Kiệu**. Ví dụ, cả 109 tin Hiệp Bình nằm ở bên kiểm thử phường mới. Khi chấm, mô hình nhận đặc điểm của các tin đó để dự đoán, rồi chương trình đối chiếu với giá đăng đã lưu. Nếu dữ liệu thiếu một trong bốn tên định sẵn, mã xếp các phường theo số tin rồi lấy bốn phường ở giữa danh sách. Nhánh chọn lại cần ít nhất tám phường sau khi lọc.
2. **Chia tin ở các phường còn lại.** Mã lấy khoảng 80% để học và 20% để kiểm thử ngẫu nhiên. Bài này kiểm tra một tin mới khi mô hình có thể đã học từ những tin khác ở cùng phường. 80/20 tính trên **2.543 tin còn lại**.
3. **Chấm điểm xong mới huấn luyện bản để lưu.** Bản chấm điểm được fit trên 2.034 tin. Bản lưu trong `price_model.pkl` được fit lại trên **2.543 tin**, gồm cả 509 tin kiểm thử ngẫu nhiên trước đó. 424 tin giữ theo phường vẫn ngoài tập fit. Các chỉ số được lưu là của lần chấm mô hình 2.034 tin.

Phạm vi giữ riêng ở đây là dữ liệu đưa vào `fit()` và lập bảng tra. Bước lọc bất thường tính trung vị trên toàn bộ CSV trước khi tách phường. Một số metadata phục vụ trang chủ cũng được tính từ toàn bộ dữ liệu đã lọc. Khi báo cáo, dùng cách nói **“rừng cây được chấm ở bốn phường nằm ngoài tập huấn luyện”**. [Mã chia tập và huấn luyện lại](../price/2_model/train.py) · [Mã tạo metadata](../price/2_model/defaults.py)

### Bảng tra giá dùng làm đối chứng ra sao?

Bảng tra (*baseline*) lấy trung vị đơn giá từ **2.034 tin học**, theo cặp **phường và loại nhà** nếu có ít nhất 5 tin trong cặp đó. Khi thiếu mẫu, nó dùng trung vị của **vùng và loại nhà**. Ví dụ, nếu trung vị căn hộ của vùng là 160.000 đ/m²/tháng, bảng tra cho một căn 60 m² là **9,6 triệu đồng/tháng**. Cả mô hình và bảng tra đều dự đoán trên cùng những tin kiểm thử, nên có thể so trực tiếp sai số của chúng. [Hàm `baseline_predict()`](../price/2_model/train.py)

### Đọc các chỉ số và kết luận có căn cứ

| Chỉ số | Cách đọc |
| --- | --- |
| **MAE** | Sai số tuyệt đối trung bình tính bằng đồng/tháng. Tin đăng 12 triệu mà đoán 10,8 triệu thì lệch 1,2 triệu. |
| **MAPE** | Tính phần trăm lệch trên từng tin rồi lấy trung bình. Với tin trên, sai số là `1,2 / 12 = 10%`. Tin 5 triệu đoán 6 triệu lệch 20%. Nếu chỉ chấm hai tin đó thì MAPE là **15%**. |
| **R²** | Mức độ mô hình giải thích sự biến động của giá so với cách dùng một giá trung bình cho mọi tin. Đọc R² cùng MAE và MAPE để biết sai bao nhiêu tiền và bao nhiêu phần trăm. |

| Bài kiểm tra | Số tin | MAPE Random Forest | MAPE bảng tra | Kết luận của lần đo |
| --- | ---: | ---: | ---: | --- |
| Tin giữ ngẫu nhiên | 509 | **9,7%** | 10,5% | Rừng tốt hơn **0,8 điểm phần trăm**. MAE của rừng khoảng 1,19 triệu đồng/tháng và R² là 0,973. |
| Bốn phường giữ riêng | 424 | 21,6% | **11,3%** | Bảng tra tốt hơn **10,3 điểm phần trăm**. MAE của rừng khoảng 2,29 triệu đồng/tháng. |

Các con số trên thuộc lần đánh giá minh họa được lưu trong workspace. Kết quả cho thấy mô hình có lợi thế nhỏ ở bài kiểm tra tin mới, trong khi bảng tra đơn giản hoạt động tốt hơn rõ rệt ở bốn phường giữ riêng. Bảng tra ở đây là đối chứng trong thí nghiệm. Đường dự đoán của API hiện dùng Random Forest. [Biểu đồ so sánh](../price/3_evaluation/figures/04_ml_vs_baseline.png) · [Mã tính điểm](../price/2_model/train.py)


## 5. Cách đọc 7 biểu đồ sau khi chạy

Bắt đầu từ **hình 04** để biết mô hình có dự đoán tốt hơn bảng tra giá hay không. **Hình 05 và 07** giúp tìm các tin và nhóm có sai số lớn. **Hình 06** cho biết mô hình dựa vào thông tin nào. Ba hình đầu mô tả giá trong dữ liệu đầu vào.

1. **Giá mỗi m² theo vùng.** Mỗi ô lớn là một loại nhà. Trong mỗi hộp, đường ngang ở giữa là trung vị và thân hộp chứa 50% số tin ở giữa. Các vòng tròn ngoài râu hộp là những tin có đơn giá cách xa phần lớn nhóm theo quy tắc của biểu đồ hộp. Chẳng hạn, ở ô phòng trọ, trung vị vùng trung tâm khoảng **240.000 đ/m²/tháng**, so với khoảng **90.000 đ/m²/tháng** ở vùng ngoài. Mỗi ô có thang dọc riêng, nên đọc số trên trục khi so giữa các loại nhà. [Hình 01](../price/3_evaluation/figures/01_price_by_zone.png)
2. **Tổng giá thuê phòng trọ theo diện tích.** Mỗi chấm là một tin phòng trọ. Trục ngang là m², trục dọc là triệu đồng/tháng. Chọn một diện tích, chẳng hạn **25 m²**, rồi nhìn thẳng lên để so giá giữa các màu. Các chấm đỏ của vùng trung tâm thường cao hơn chấm xanh của vùng ngoài tại cùng diện tích. [Hình 02](../price/3_evaluation/figures/02_price_by_area.png)
3. **Đơn giá theo vị trí.** Mỗi chấm nằm tại tọa độ của một tin. Trục ngang là kinh độ, trục dọc là vĩ độ. Màu đỏ hoặc cam biểu thị đơn giá cao hơn màu xanh. Thang màu dùng log để nén chênh lệch, nên dùng màu để so tương đối. Cụm đỏ cam ở giữa là nơi các tin có đơn giá cao tập trung trong bộ dữ liệu này. [Hình 03](../price/3_evaluation/figures/03_price_map.png)
4. **Random Forest so với bảng tra giá.** Cột xanh là mô hình, cột xám là bảng tra trung vị. Cột càng thấp thì sai số phần trăm trung bình (MAPE) càng nhỏ. Với tin được chừa ra để kiểm thử, mô hình nhỉnh hơn (**9,7% so với 10,5%**). Với bốn phường được chừa nguyên, bảng tra tốt hơn rõ rệt (**11,3% so với 21,6%**). Đây là dấu hiệu mô hình trong lần đo này khó áp dụng sang phường mới. [Hình 04](../price/3_evaluation/figures/04_ml_vs_baseline.png)
5. **Giá dự đoán so với giá đăng.** Đọc một chấm theo cặp **(giá đăng, giá dự đoán)**, cả hai tính bằng triệu đồng/tháng. Đường đỏ là chỗ hai giá bằng nhau. Chấm nằm phía trên đường đỏ là dự đoán cao hơn giá đăng, chấm nằm phía dưới là thấp hơn. Ví dụ, chấm ở `(30, 35)` sẽ tương ứng với một tin đăng 30 triệu mà mô hình đoán 35 triệu, lệch 5 triệu. Khoảng lệch đọc theo chiều dọc. [Hình 05](../price/3_evaluation/figures/05_predicted_vs_actual.png)
6. **Thông tin nào mô hình dựa vào nhiều nhất?** Notebook tráo các giá trị của từng nhóm đặc trưng giữa các tin, giữ nguyên giá đăng, rồi đo sai số tăng bao nhiêu. Khi tráo vị trí, MAPE tăng **46,1 điểm phần trăm**, từ khoảng **9,7% lên 55,8%**. Kết quả cho thấy mô hình phụ thuộc mạnh vào vị trí trên tập này. Với diện tích, phép thử chỉ tráo diện tích đầu vào của rừng cây. Phép nhân cuối để tính tổng tiền thuê vẫn dùng diện tích gốc của từng tin. [Hình 06](../price/3_evaluation/figures/06_feature_importance.png)
7. **Nhóm nào mô hình hay đoán lệch?** Đường đỏ ngang là MAPE chung **9,7%**. Cột trên đường đỏ có sai số cao hơn mức chung. Chữ `n` là số tin dùng để đo cột đó. Ví dụ, phòng trọ có sai số **10,8% trên 177 tin**. Nhóm phường có tối đa 10 tin huấn luyện hiện **36,9%**, nhưng `n=1` nghĩa là con số này đến từ đúng một tin kiểm thử, quá ít để kết luận cho cả nhóm. [Hình 07](../price/3_evaluation/figures/07_error_by_group.png)

Khi thay dữ liệu, lưu ý rằng hình 04 và 07 đọc `metrics.json`. Hình 05 và 06 tập lại một bản đánh giá trong notebook theo danh sách bốn phường định sẵn. Nếu `train.py` phải chọn các phường thay thế vì dữ liệu thay đổi, hai nhóm hình có thể dùng những tập tin khác nhau. Khi báo cáo sai số của lần train, lấy số từ `metrics.json`. [Notebook đánh giá](../price/3_evaluation/evaluate.ipynb)

## 6. Từ file mô hình đến giá hiển thị trên web

### Hai file được tạo sau khi huấn luyện

- **`price/artifacts/metrics.json`** là báo cáo cho người đọc và notebook. Nó chứa số tin, MAE, MAPE, R² và sai số theo nhóm. Bạn có thể mở bằng trình soạn thảo.
- **`price/artifacts/price_model.pkl`** là gói mà Python nạp để dự đoán. Nó chứa các cây đã fit, danh sách đặc trưng theo thứ tự, phiên bản scikit-learn, thời điểm huấn luyện, các chỉ số, tọa độ đại diện theo phường, thông số của một căn điển hình và khoảng đầu vào theo loại nhà. Tọa độ đại diện là trung bình tọa độ của các tin còn lại sau khi lọc theo từng phường. [Mã lưu gói mô hình](../price/2_model/train.py) · [Mã tạo thông số mặc định](../price/2_model/defaults.py)

### Xuất bản sang AI service

`make publish` áp dụng hai điều kiện dưới đây trên tập kiểm thử ngẫu nhiên. Tập này có **509 tin** trong lần minh họa.

1. MAPE của Random Forest phải bằng hoặc thấp hơn MAPE của bảng tra.
2. R² của Random Forest phải lớn hơn 0,8.

Sai số ở bốn phường được giữ riêng có trong báo cáo. Vì ngưỡng hiện tại dùng hai chỉ số trên tập ngẫu nhiên, các số minh họa **đạt ngưỡng này** dù bảng tra thắng ở phường mới. Log `WEAK GROUP` cảnh báo về nhóm loại nhà hoặc vùng có ít nhất 30 tin kiểm thử và MAPE cao hơn 1,5 lần mức chung.

Sau khi vượt ngưỡng, script sao lưu model đích nếu có, copy gói mới vào `hs-ai-service/src/homespace_ai/pricing/models/price_model.pkl` và chạy `tests/unit/test_price_estimate.py` ở AI service. Nếu kiểm thử lỗi và đã có bản sao lưu, script khôi phục bản cũ. Thành công ở bước này xác nhận file đã được bàn giao trong workspace và bài kiểm thử đi kèm đã qua. Môi trường đang chạy cần nạp model mới. Triển khai lên máy chủ là bước riêng. [Mã xuất bản và khôi phục](../price/2_model/publish_model.py)

### Một lượt người dùng bấm xem giá

1. **Website gửi yêu cầu.** Ở mục **Tham khảo giá thuê nhà**, người dùng chọn phường, loại nhà và có thể thay đổi các thông số như diện tích, nội thất hoặc số phòng. API theo khu vực dùng tọa độ đại diện của phường và thông số căn điển hình trong gói mô hình, rồi ghi đè các trường người dùng nhập. API ước tính cho một tin cụ thể có thể nhận trực tiếp đặc điểm và tọa độ của tin.
2. **Dịch vụ dựng lại đúng 28 đặc trưng.** Khi nạp gói, nó kiểm tra phiên bản scikit-learn và danh sách đặc trưng. Cây đọc theo đúng vị trí của từng số, nên đổi ý nghĩa hoặc thứ tự đầu vào có thể dẫn đến dự đoán sai. Dịch vụ cache gói sau khi nạp. Để tiến trình đang chạy đọc file đã thay, quy trình hiện tại là khởi động lại AI service.
3. **Dịch vụ trả tiền thuê tham khảo.** Nó gọi mô hình đã fit, đổi log đơn giá qua `exp()` và nhân diện tích. Lần gọi này dự đoán trên mô hình hiện có. Giá của người dùng có thể tham gia vào lần học sau khi tin đã được đăng và lọt vào một đợt xuất dữ liệu mới.

Ví dụ, với giá ước tính **10,8 triệu đồng/tháng** và MAPE chung **9,7%**, dịch vụ tính cận dưới bằng `10,8 × (1 − 0,097)` và cận trên bằng `10,8 × (1 + 0,097)`. Sau khi làm tròn tới 100.000 đồng, dải minh họa là **9,8–11,8 triệu đồng/tháng**. Dải này là phép cộng trừ sai số trung bình của bài kiểm tra ngẫu nhiên. Xác suất giá niêm yết của một căn cụ thể rơi vào dải chưa được đo bằng cách tính đó.

Luồng theo khu vực cần có tọa độ phường và thông số căn điển hình trong gói. Nó trả thông báo thiếu số liệu nếu chưa có phường tương ứng. Nó cũng kiểm tra diện tích và, với căn hộ hoặc nhà, số phòng được nhập so với khoảng dữ liệu đã lưu theo loại nhà. Điều này giúp giới hạn một số trường hợp người dùng yêu cầu dự đoán ngoài phạm vi đã chuẩn bị. [Thông tin vận hành của repo](HUONG_DAN_TRAIN.md)

API giải thích giá cho một tin có thể thử từng thay đổi, ví dụ thêm máy lạnh, rồi dự đoán lại và lấy chênh lệch với giá mô hình trả cho căn gốc. Con số đó là phản ứng của mô hình với một giả định cho căn cụ thể. Hình 06 đo một câu hỏi khác là sai số của mô hình thay đổi ra sao trên cả tập kiểm thử khi tráo thông tin một đặc trưng.

## 7. Tự chạy để hiểu từng bước

Từ thư mục `hs-machine-learning`, bạn có thể xem kết quả đã có trước khi chạy lại. Hai lệnh dưới dùng PowerShell và chỉ đọc file.

```powershell
Get-Content price/data/listings.csv -TotalCount 1
Get-Content price/artifacts/metrics.json
```

Ở CSV, hãy tìm `price`, `area_m2`, `category` và cặp `lat`, `lon`. Ở báo cáo, hãy tìm `n_train`, `n_test`, `n_held_out_rows`, rồi đối chiếu bốn giá trị MAPE với hai cặp cột ở hình 04. Nếu file báo cáo chưa tồn tại, bước `make model` sẽ tạo nó.

| Khi bạn muốn | Lệnh | Nơi xem kết quả |
| --- | --- | --- |
| Chỉ lấy lại tin từ DB local | `make data` | `price/data/listings.csv` được ghi lại. |
| Huấn luyện trên CSV đang có | `make model` | Terminal in số lượng tin và chỉ số. Thư mục `price/artifacts/` nhận báo cáo và model mới. |
| Vẽ lại 7 hình | `make charts` | Notebook `evaluate.ipynb` và thư mục `price/3_evaluation/figures/`. |
| Bàn giao model sau khi đã xem kết quả | `make publish` | Terminal báo kết quả kiểm tra và file đích trong `hs-ai-service`. |
| Chạy cả quy trình local | `make train` | Thực hiện các bước xuất dữ liệu, học, vẽ và xuất bản theo Makefile. |

Để thực hành cách đọc, có thể chạy riêng `make model` rồi `make charts` trên CSV có sẵn. Cặp lệnh này cập nhật model trong repo ML và các hình. Bước copy sang AI service nằm trong `make publish`. Kiểm tra `git status --short` trước nếu bạn muốn giữ các bản CSV, notebook hoặc hình đang sửa. [Makefile](../Makefile) · [Điều kiện cài đặt và cách chạy](HUONG_DAN_TRAIN.md)

### Đọc log khi một bước dừng

| Log hoặc tình huống | Kiểm tra ở đâu |
| --- | --- |
| `No listings in price/data/listings.csv` | Mở CSV. Nếu chỉ có tên cột, kiểm tra DB nguồn và số tin đáp ứng các điều kiện trong truy vấn SQL. |
| `Fewer than 1,500 listings` | Mã in cảnh báo về độ đầy đủ dữ liệu. Lệnh vẫn có thể tiếp tục. |
| `Need data from at least 8 wards` | Sau khi lọc, nhánh chọn bốn phường thay thế thiếu số lượng phường. |
| `NOT PASSED` | Đọc MAPE của mô hình so với bảng tra và giá trị R² trên tập ngẫu nhiên. Báo cáo và model local đã có từ bước huấn luyện, còn bước xuất bản thông thường dừng tại đây. |
| AI service báo HTTP 503 khi xem giá | Xem log lúc nạp model, đường dẫn file đích, phiên bản scikit-learn và danh sách đặc trưng. |

## 8. Trình bày trước sếp

Chuẩn bị ba thứ để mở trong buổi trình bày. Sơ đồ ở mục 4 minh họa hai bài kiểm tra. Hình 04 đưa ra kết quả rõ nhất. Một ví dụ căn hộ 60 m² minh họa sản phẩm trả về gì.

### Đoạn nói khoảng 90 giây

> HomeSpace dùng thông tin từ các tin đã đăng để gợi ý giá thuê theo tháng. Mỗi tin cũ có đặc điểm và đáp án là giá niêm yết. Chúng em đổi giá về đơn giá mỗi mét vuông rồi dùng Random Forest, gồm 200 cây quyết định, để học mối liên hệ giữa đơn giá với vị trí, diện tích, nội thất và tiện ích. Ví dụ, nếu mô hình dự đoán 180 nghìn đồng mỗi mét vuông cho một căn 60 mét vuông, hệ thống sẽ gợi ý khoảng 10,8 triệu một tháng.
>
> Chúng em kiểm tra hai tình huống. Một là đoán giá của tin chưa gặp. Hai là chừa nguyên dữ liệu của bốn phường để xem mô hình dự đoán ra sao ở địa bàn mới. Trên bộ tin mô phỏng, mô hình sai trung bình 9,7% ở bài thứ nhất, nhỉnh hơn bảng tra trung vị ở mức 10,5%. Sang bốn phường giữ riêng, mô hình sai 21,6%, còn bảng tra sai 11,3%. Nghĩa là lợi ích hiện thấy tập trung ở bài kiểm tra tin mới và còn hạn chế khi sang địa bàn mới.
>
> Hệ thống đã có quy trình từ lấy dữ liệu, huấn luyện, so sánh đến bàn giao model cho AI service. Để đánh giá mức độ tin cậy khi dùng cho thị trường thật, bước tiếp theo là đo lại trên tin thật được giữ riêng theo thời gian và theo địa bàn.

### Những câu dễ được hỏi

| Câu hỏi | Cách trả lời |
| --- | --- |
| **Dùng mô hình làm gì khi đã có bảng tra?** | Bảng tra dùng vị trí hành chính và loại nhà. Random Forest có thể điều chỉnh đơn giá theo nhiều đặc điểm của căn. Trong lần đo hiện có, lợi thế này nhỏ ở tập ngẫu nhiên và đảo chiều ở bốn phường giữ riêng. |
| **Giữ nguyên bốn phường để làm gì?** | Để mô phỏng mở rộng sang khu vực mà rừng cây chưa học. Nếu chỉ bỏ ngẫu nhiên từng tin, dữ liệu học có thể vẫn chứa nhiều tin ngay trong phường của căn cần dự đoán. |
| **Vì sao dùng 200 cây?** | Mỗi cây có thể chia dữ liệu khác nhau. Lấy trung bình giúp kết quả bớt phụ thuộc vào một cây đơn lẻ. 200 là cấu hình đang dùng trong repo. |
| **Sai số 9,7% có đảm bảo cho từng căn không?** | 9,7% là trung bình của các phần trăm sai số tuyệt đối trên 509 tin của bài kiểm tra ngẫu nhiên. Có căn lệch ít hơn và có căn lệch nhiều hơn, như các điểm xa đường đỏ ở hình 05. |
| **Tại sao qua ngưỡng dù sai nhiều ở phường mới?** | Script hiện so MAPE với bảng tra và kiểm tra R² trên tập ngẫu nhiên. Hai số ở phường mới được lưu để đánh giá khả năng mở rộng sang địa bàn khác. |
| **Có dùng ChatGPT để tính giá mỗi lần không?** | Giá do Random Forest trong gói `.pkl` tính từ các đặc trưng dạng số. AI service nạp gói đã huấn luyện rồi chạy hàm dự đoán. |
| **Có thể nói mô hình biết giá thị trường TP.HCM chưa?** | Có thể nói mô hình gợi ý giá niêm yết trong phạm vi các loại tin và địa bàn đã được chuẩn bị. Muốn công bố sai số thị trường, cần biết nguồn tin và đo trên tập tin thật đại diện cho phạm vi sử dụng. |

## 9. Tự kiểm tra trước khi trình bày

Thử trả lời bằng lời của mình rồi mới đọc đáp án.

1. **Tin 50 m² có giá đăng 10 triệu. Đáp án y đưa vào cây là gì?** Đơn giá là 200.000 đ/m²/tháng. Giá trị đưa vào cây là `log(200.000)`.
2. **Vì sao tập 80/20 tính trên 2.543 tin?** Vì 424 tin của bốn phường đã được đưa sang bài kiểm tra địa bàn mới trước khi chia.
3. **Nếu hình 05 có một điểm ở `(20, 17)`, mô hình sai theo hướng nào?** Giá đăng là 20 triệu, dự đoán 17 triệu. Mô hình đoán thấp 3 triệu, tương đương sai số tuyệt đối 15% với tin đó.
4. **Nhìn hình 04, cách nào tốt hơn khi gặp phường mới?** Bảng tra có MAPE 11,3%, thấp hơn 21,6% của Random Forest trên 424 tin thuộc bốn phường đó.
5. **Sau `make model`, file nào để bạn đọc và file nào để dịch vụ dùng?** Bạn đọc `metrics.json`. Dịch vụ dùng bản `price_model.pkl` đã được bàn giao sang repo AI service.

### Muốn lần theo mã từ đầu đến cuối

| Bạn muốn tìm | Mở tệp |
| --- | --- |
| Điều kiện lấy tin từ PostgreSQL | [`export_listings.psql`](../price/1_prepare_data/export_listings.psql) |
| Danh sách số đưa vào mô hình | [`features.py`](../price/2_model/features.py) |
| Chỗ chia dữ liệu, fit cây và tính sai số | [`train.py`](../price/2_model/train.py) |
| Chỗ tạo căn điển hình và tọa độ đại diện | [`defaults.py`](../price/2_model/defaults.py) |
| Cách tạo từng biểu đồ | [`evaluate.ipynb`](../price/3_evaluation/evaluate.ipynb) |
| Điều kiện copy và kiểm thử model | [`publish_model.py`](../price/2_model/publish_model.py) |
| Cách AI service nạp model và tính giá | Trong repo `hs-ai-service`, mở `src/homespace_ai/pricing/estimator.py`. |
| Cách website tra giá của một căn điển hình | Trong repo `hs-ai-service`, mở `src/homespace_ai/pricing/area_reference.py`. |
