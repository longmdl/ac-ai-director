"""Verbatim script captions, split into chunks; timing proportional to characters inside each spoken line."""
import json
CH={1:["Trung bình 1 lobby online|trong AC kiểu"],
2:["Chúng ta có thể cho rằng","mấy thằng này chạy ẩu,","nhưng bản thân turn 1|cũng đã rất khó lường"],
3:["Một nghiên cứu phân tích|44 chặng F1","trong mùa giải 2022–23","ghi nhận 36 chặng|có ít nhất một sự cố","ngay trong vòng đầu tiên."],
4:["Vậy làm thế nào để sống sót","qua cái nơi khốn nạn này?","Sau đây chúng tôi sẽ chỉ ra","4 lỗi sai phổ biến cùng cách sửa","để giúp các bạn|vượt cạn thành công nhé."],
5:["Lỗi đầu tiên là weaving,","lạng lách đánh võng|để tìm chỗ trống","khi chuẩn bị vào turn 1,","điều này sẽ làm loạn đội hình","và biến bản thân trở thành|1 đối tượng khó lường,","khiến đối thủ xung quanh","không thể xử lí 1 cách an toàn"],
6:["Thay vào đó, hãy giữ đội hình|lâu nhất có thể,","và trở nên dễ đoán hơn,","đợi qua được turn 1|rồi mới bung sức."],
7:["Lỗi thứ 2 là cố gắng overtake","một cách quyết liệt quá mức.","Thường gặp ở những người|hay chơi offline với máy.","Nhưng chơi online thì khác,","các bạn không đối đầu|với những con máy","được lập trình sẵn,","mà là những con người|với những cái tôi rất lớn,","và họ sẽ không để bạn|muốn làm gì thì làm đâu."],
8:["Thay vào đó, hãy kiên nhẫn|chờ phía sau lưng đối thủ","và tập trung cho|1 pha thoát cua tốt hơn.","Nếu có cơ hội thì cứ tận dụng.","Nhưng không nhất thiết phải|overtake bằng mọi giá."],
9:["Lỗi thứ 3 chính là|không phán đoán được điểm phanh.","Khi xuất phát, tốc độ của bạn|chậm hơn rất nhiều","so với lúc tập hotlap,","khiến cho điểm phanh|bị thay đổi.","Nếu phanh sớm quá|thì bị người khác ủn đít,","trễ quá thì ủn đít người khác"],
10:["Để biết chính xác|điểm phanh ở đâu,","bạn cần dành thời gian|để tập xuất phát","mỗi khi đua ở 1 trường đua mới,","chỉ cần vài lần|là sẽ quen ngay"],
11:["Lỗi cuối cùng chính là|bạn sợ turn 1","đến mức không dám làm gì hết,","dạt hẳn ra ngoài đứng chờ","cho người ta đi hết|rồi bạn mới đi.","Đúng là sẽ không bị tai nạn","nhưng như vậy là quá nhót."],
12:["Thay vào đó, hãy tự mọc|2 hòn bi trong quần","và dũng cảm lên, đừng có sợ.","Hãy quan sát khoảng trống,","chọn một đường chạy hợp lý","và quyết định dứt khoát"],
13:["Turn 1 là nơi|rất nhiều người mắc lỗi.","Nếu bạn bình tĩnh|và xử lý tốt,","đôi khi chỉ cần giữ được|đường chạy của mình","là đã có thể nhặt được|một, hai vị trí miễn phí rồi."],
14:["Và đó chính là|4 cách khắc phục hiệu quả nhất","để bạn không còn sợ turn 1 nữa.","Nếu thấy hay, hãy theo dõi|Saigon United Motorsport","để không bỏ lỡ|những tập academy tiếp theo nhé."]}
# v6 (friend's voice-over, rewritten script, 25 Dec 2026)
CH_V6={1:["Trung bình mấy cái lobby online|trong simracing kiểu..."],
2:["Xem xong đoạn này|thì ai nhìn cũng tưởng","mấy ông này chạy ẩu,","nhưng công tâm mà nói,","Turn 1 vốn đã rất khó lường."],
3:["Nói có sách, mách có chứng","luôn cho nó uy tín nè:","có một thống kê là|trong 44 chặng F1","của mùa 2022 và 23,","thì có tới 36 chặng|có va chạm","ngay trong vòng đầu tiên."],
4:["Nghe là thấy áp lực rồi ha.","Thế làm sao có thể sống sót","qua cái cửa ải đau tim này?","Hôm nay cùng mình điểm qua","4 lỗi hay gặp nhất","cùng với cách xử lý gọn nhất","để anh em qua Turn 1|nhẹ đầu hơn nhé."],
5:["Đầu tiên, bắt đầu|từ lỗi nhẹ nhất nhé:","lỗi đầu là weaving,","có nghĩa là đánh võng,|lạng lách,","tìm kiếm chỗ trống cho mình","trước khi phanh vào Turn 1.","Mấy bạn mà làm vậy|thì dễ bị vỡ đội hình,","và biến mình thành|một mục tiêu khó đoán đó,","từ đó làm cho|anh em xung quanh","lỡ có chuyện gì xảy ra","thì cũng không kịp xoay xở."],
6:["Cho nên ở ca này,","tốt nhất bạn cứ giữ line|cho thẳng nhất có thể,","để người ta còn đoán được,","và rồi khi đã qua|Turn 1 an toàn","rồi hẵng bung các chiêu thức|khác của mình nhé."],
7:["Tiếp theo đó,|sang tới lỗi thứ hai,","là lao lên quá máu|ở mấy mét đầu.","Cái này là hay dính","nếu ai mà quen đua AI nè.","Khi mà ra online thì khác hẳn,","đối thủ là người thật,","cái tôi cũng to không kém,","chẳng ai nhường sẵn|cho mình chen đâu."],
8:["Thay vì đâm đầu chen vào,","bạn cứ nhẫn nại bám đuôi,","canh góc thoát cua|sao cho đẹp.","Khi có khe mở thật|thì hẵng chui,","chứ đừng cố đè|bằng mọi giá nhé."],
9:["Kế tiếp là câu chuyện|phanh xe","làm lệch điểm phanh.","Hãy nhớ rằng, lúc start|thì đoàn rất đông,","tốc độ thực tế sẽ khác xa|lúc chạy hotlap.","Mình mà phanh sớm quá|sẽ dễ bị ủi từ sau,","còn phanh muộn thì thành ra|lại đi ủi người khác."],
10:["Ở lỗi này, muốn chắc tay","thì nhớ mỗi khi|sang track mới,","hãy dành một ít phút|tập xuất phát nhé.","Tin tui đi,","vài lần là bắt nhịp|được ngay thôi."],
11:["Cuối cùng, lỗi nằm ở bạn,","bạn sợ Turn 1 đến mức","không dám đối diện với nó.","Bạn tấp hẳn ra lề,","đợi cả đoàn đi hết|rồi mới dám đạp ga đi theo.","Cái này thì|đỡ tai nạn thật đấy,","nhưng thế thì còn gọi gì|là chơi nữa."],
12:["Nên khúc này|hãy cứ cứng cáp lên,","phải có tâm lý|\"mình sẽ làm được\".","Liếc nhanh tìm|các khoảng trống,","chọn line hợp lý,|rồi điểm phanh,","sau đó bẻ lái dứt khoát,","tận hưởng cuộc đua sau này."],
13:["Nhìn chung lại thì|cho dù bạn là ai,","Turn 1 lúc nào|cũng đầy sợ hãi","nhưng không có nghĩa là","không đối diện với nó được.","Bạn chỉ cần giữ cái đầu lạnh","và cứ bám line thật chuẩn,","nhiều khi chẳng cần làm gì","cũng lụm được 1–2 slot|miễn phí đó nha."],
14:["Và đó chính là bốn cách|khắc phục hiệu quả nhất","để giúp anh em bớt rén hơn|khi vào Turn 1.","Nếu thấy hay, hãy nhớ theo dõi|Saigon United Motorsport","để không bỏ lỡ những tập|academy tiếp theo nhé.","Chào mọi người!"]}
SC=[l.strip() for l in open("docs/script.txt",encoding="utf8") if l.strip()]
if SC[0].startswith("Trung bình mấy cái"): CH=CH_V6
SP=json.load(open("data/voice_spans.json"))
CAPS=[]
import os, edit
def _words(n):
    """faster-whisper word times of take n (v3 voice), shifted to output time"""
    p=f"{edit.STT_DIR}/L{n}_v1.json"
    if not os.path.exists(p): return None
    on=edit.SP[n][0]; return [(edit.VO[n]+w["s"]-on, edit.VO[n]+w["e"]-on) for w in json.load(open(p,encoding="utf8"))]
for n,ch in CH.items():
    flat=" ".join(c.replace("|"," ") for c in ch)
    assert " ".join(flat.split())==" ".join(SC[n-1].split()),(n,flat,SC[n-1])
    a,b=SP[str(n)]; W=_words(n); nw=[len(c.replace("|"," ").split()) for c in ch]; tot=sum(nw); L=[len(c) for c in ch]; tc=sum(L); t=a; cw=0
    for k,c in enumerate(ch):
        if W:   # chunk boundaries at the spoken words (word-count fraction mapped onto the transcript)
            s0=W[min(len(W)-1,round(cw/tot*len(W)))][0] if k else a; cw+=nw[k]
            e0=W[min(len(W)-1,round(cw/tot*len(W))-1)][1] if k<len(ch)-1 else b
        else:
            s0=t; e0=t+(b-a)*L[k]/tc; t=e0
        CAPS.append((round(s0,3),round(e0+(0.25 if k==len(ch)-1 else 0),3),c))
if __name__=="__main__": print(len(CAPS),"captions ok")
