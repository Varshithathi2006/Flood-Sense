from unittest.mock import patch
import numpy as np
from PIL import Image
from audit.phase1_smoke import run
from dashboard import server

def test_targeted_report_regressions():
    result = run()
    assert result["passed"] == result["total"], [r["case"] for r in result["cases"] if not r["pass"]]

def test_research_grid_preserves_ratio_and_bounds():
    with patch.object(server, "research_b0_enabled", return_value=True), patch.object(server, "ENABLE_FINETUNED_SEGFORMER", False):
        assert server._analysis_grid(Image.new("RGB", (400, 300)), "segformer") == (400, 300)
        assert server._analysis_grid(Image.new("RGB", (300, 400)), "segformer") == (300, 400)
        assert server._analysis_grid(Image.new("RGB", (300, 400)), "classical") == (512, 512)

def test_pool_only_image_has_no_flood_proxy():
    result = server.extract_metrics_from_class_mask(np.full((20,20),8,dtype=np.uint8))
    assert result["damage_summary"]["flood_coverage_pct"] == 0
    assert result["damage_summary"]["damage_severity_score"] == 0
    assert result["water"]["pool_coverage_pct"] == 100
    assert result["analysis_grid"]["pixels"] == 400
