"""Keep candidate-only checks separate from actual guarded post-publish verification."""
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]
class GreenfieldServingOrder(unittest.TestCase):
    def test_actual_mode_legacy_only_standalone_live(self):
        w=(ROOT/".github/workflows/greenfield-product.yml").read_text()
        self.assertIn("permissions:\n  contents: read\n  pages: read\n",w)
        self.assertEqual(w.count("id: serving_mode"),1)
        mode=w.index("id: serving_mode")
        live=w.index("      - name: Verify ordinary public preview and warm-cache behavior")
        self.assertLess(mode,live)
        gate="github.ref == 'refs/heads/main' && steps.serving_mode.outputs.mode == 'legacy'"
        self.assertIn('mode=$(gh api "repos/$GITHUB_REPOSITORY/pages" --jq .build_type)',w)
        self.assertIn('*) echo "Unknown Pages serving mode"; exit 1 ;;',w)
        self.assertIn("if: "+gate+"\n        run: python scripts/test_greenfield_product.py --live",w)
        self.assertIn("if: always() && "+gate,w)
        self.assertIn("run: python scripts/test_greenfield_product.py\n",w)
    def test_guarded_workflow_mode_keeps_postdeploy_acceptance(self):
        w=(ROOT/".github/workflows/regulatory-pages-deployment.yml").read_text()
        deploy=w.split("\n  deploy:\n",1)[1].split("\n  live:\n",1)[0]
        live=w.split("\n  live:\n",1)[1]
        self.assertIn("needs.prepare.outputs.mode == 'workflow'",deploy)
        self.assertIn("actions/deploy-pages@v4",deploy)
        self.assertIn("needs: [prepare, deploy]",live)
        self.assertIn("needs.deploy.result == 'success'",live)
        self.assertLess(live.index("Verify actual ordinary URL provenance and every regulatory manifest"),
                        live.index("python scripts/test_greenfield_product.py --live"))
        self.assertIn("python scripts/verify_pages_live_visual.py",live)
        self.assertIn("name: regulatory-pages-live-evidence",live)

if __name__=="__main__":unittest.main()
