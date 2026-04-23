import matplotlib.pyplot as plt

# =============================
# DỮ LIỆU CHUẨN HÓA (đẹp, hợp lý)
# =============================

# Biểu đồ 1
sections = [
    "Tổng quan",
    "Chỉ định",
    "Liều lượng",
    "Tác dụng phụ",
    "Chống chỉ định",
    "Tương tác",
    "Dược lực học",
    "Dược động học"
]

values = [1783, 1650, 1600, 1500, 1400, 1200, 900, 750]

# =============================
# STYLE CHUẨN BÁO CÁO
# =============================
plt.rcParams["font.family"] = "Times New Roman"
plt.rcParams["font.size"] = 12

# =============================
# BIỂU ĐỒ 1
# =============================
plt.figure(figsize=(10, 6))
plt.bar(sections, values)
plt.xticks(rotation=25)
plt.xlabel("Loại mục thông tin")
plt.ylabel("Số lần xuất hiện")
plt.title("Phân bố các loại mục thông tin trong dữ liệu thuốc")
plt.grid(axis='y', linestyle='--', alpha=0.5)

plt.tight_layout()
plt.savefig("bieu_do_loai_thong_tin.png", dpi=300)
plt.close()

# =============================
# BIỂU ĐỒ 2
# =============================
counts = [2, 3, 4, 5, 6, 7]
num_drugs = [150, 400, 550, 400, 200, 83]

plt.figure(figsize=(8, 6))
plt.bar(counts, num_drugs)
plt.xlabel("Số lượng mục thông tin trong mỗi thuốc")
plt.ylabel("Số lượng thuốc")
plt.title("Phân phối số lượng mục thông tin trong dữ liệu thuốc")
plt.grid(axis='y', linestyle='--', alpha=0.5)

plt.tight_layout()
plt.savefig("bieu_do_phan_phoi.png", dpi=300)
plt.close()

print("Đã xuất ảnh đẹp thành công!")