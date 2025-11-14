# 分支高斯導出指南 (Branch-Separated Gaussian PLY Export Guide)

## 功能說明 (Overview)

NoPoSplat 使用兩個並行的網絡分支（heads）來生成高斯：
- **分支 0 (Branch 0)**: 處理第一個視角的高斯
- **分支 1 (Branch 1)**: 處理第二個（及其他）視角的高斯

預設情況下，這兩個分支的高斯會被合併成一個 PLY 檔案。這個新功能允許你將每個分支的高斯分別導出為獨立的 PLY 檔案。

---

## 使用方法 (How to Use)

### 1. 在配置文件中啟用功能

編輯你的配置文件（例如 `config/model/encoder/noposplat.yaml`），設置：

```yaml
visualizer:
  export_ply: true                    # 啟用 PLY 導出
  export_ply_per_branch: true         # 啟用分支分離導出
```

### 2. 運行訓練或評估

正常運行你的訓練或評估腳本。當可視化步驟執行時，PLY 檔案會自動生成。

### 3. 輸出文件位置

生成的 PLY 檔案會保存在：

```
outputs/gaussians/{run_name}/
  ├── 000000.ply                    # 合併的所有高斯 (如果 export_ply=true)
  ├── 000000_per_branch_branch0.ply # 分支 0 的高斯
  ├── 000000_per_branch_branch1.ply # 分支 1 的高斯
  ├── 000100.ply
  ├── 000100_per_branch_branch0.ply
  └── 000100_per_branch_branch1.ply
```

---

## 檔案命名規則 (File Naming Convention)

- **合併檔案**: `{step:06d}.ply`
  - 例如: `000000.ply`, `001000.ply`

- **分支檔案**: `{step:06d}_per_branch_branch{branch_id}.ply`
  - 例如: `000000_per_branch_branch0.ply`
  - 例如: `000000_per_branch_branch1.ply`

---

## 範例配置 (Example Configuration)

對於雙視角模型 (2-view model):

```yaml
model:
  encoder:
    name: noposplat
    visualizer:
      num_samples: 8
      min_resolution: 256
      export_ply: true
      export_ply_per_branch: true  # 導出分支分離的 PLY
```

對於多視角模型 (multi-view model, 3+ views):

```yaml
model:
  encoder:
    name: noposplat_multi
    visualizer:
      num_samples: 8
      min_resolution: 256
      export_ply: true
      export_ply_per_branch: true  # 每個視角一個 PLY 檔案
```

---

## 技術細節 (Technical Details)

### 實現方式

1. **PLY 導出函數** (`src/model/ply_export.py`):
   - 新增 `export_ply_per_branch()` 函數
   - 接受帶有 view 維度的張量
   - 對每個 view 分別調用原始的 `export_ply()` 函數

2. **Encoder 修改** (`src/model/encoder/encoder_noposplat.py` 和 `encoder_noposplat_multi.py`):
   - 在 `visualization_dump` 中添加 per-view 數據：
     - `scales_per_view`: 每個視角的尺度參數
     - `rotations_per_view`: 每個視角的旋轉參數
     - `harmonics_per_view`: 每個視角的球諧函數係數

3. **Visualizer 更新** (`src/model/encoder/visualization/encoder_visualizer_epipolar.py`):
   - 檢查 `cfg.export_ply_per_branch` 選項
   - 使用 per-view 數據調用新的導出函數

### 數據格式

每個分支的 PLY 檔案包含：
- **位置 (means)**: 3D 座標 (x, y, z)
- **尺度 (scales)**: 3 個縮放參數 (log scale)
- **旋轉 (rotations)**: 四元數 (w, x, y, z)
- **不透明度 (opacity)**: 單一標量值
- **顏色/特徵 (harmonics)**: 球諧函數係數（預設只保存 DC 分量以節省空間）

---

## 常見問題 (FAQ)

**Q: 為什麼要分別導出每個分支？**
A: 分別導出可以讓你：
   - 分析每個視角產生的高斯品質
   - 調試單一分支的問題
   - 使用不同的渲染參數處理不同分支
   - 在後處理中選擇性地使用某些分支

**Q: 檔案大小會變多大？**
A: 分支分離的檔案總大小約等於合併檔案的大小，因為它們包含相同的數據，只是分開存儲。

**Q: 可以只導出某一個分支嗎？**
A: 目前實現會導出所有分支。如果需要只導出特定分支，可以修改 `export_ply_per_branch()` 函數添加分支選擇參數。

**Q: 支援 3 個以上的視角嗎？**
A: 是的！使用 `noposplat_multi` 編碼器時，會為每個輸入視角生成一個分支 PLY 檔案。

---

## 程式碼範例 (Code Example)

如果你想在自己的腳本中使用這個功能：

```python
from pathlib import Path
from src.model.ply_export import export_ply_per_branch

# 假設你有 per-view 的高斯數據
# means: (num_views, num_gaussians, 3)
# scales: (num_views, num_gaussians, 3)
# rotations: (num_views, num_gaussians, 4)
# harmonics: (num_views, num_gaussians, 3, d_sh)
# opacities: (num_views, num_gaussians)

export_ply_per_branch(
    means=means_per_view,
    scales=scales_per_view,
    rotations=rotations_per_view,
    harmonics=harmonics_per_view,
    opacities=opacities_per_view,
    base_path=Path("output/scene.ply"),
    save_sh_dc_only=True,  # 只保存 DC 分量以節省空間
)

# 這會生成：
# - output/scene_branch0.ply
# - output/scene_branch1.ply
# - ...
```

---

## 相關檔案 (Related Files)

- `src/model/ply_export.py`: PLY 導出函數
- `src/model/encoder/encoder_noposplat.py`: 雙視角編碼器
- `src/model/encoder/encoder_noposplat_multi.py`: 多視角編碼器
- `src/model/encoder/visualization/encoder_visualizer_epipolar.py`: 可視化器
- `config/model/encoder/noposplat.yaml`: 配置文件

---

## 貢獻者 (Contributors)

這個功能由 Claude 添加，用於支援分支分離的高斯 PLY 導出。
