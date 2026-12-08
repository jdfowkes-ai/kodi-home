import pathlib
import unittest


class ProviderBoundaryTests(unittest.TestCase):
    def test_episode_metadata_never_opens_umbrella_episode_directory(self):
        source = (pathlib.Path(__file__).resolve().parents[1] / "addon/plugin.py").read_text(
            encoding="utf-8")
        self.assertNotIn('"action": "episodes", "tvshowtitle"', source)
        self.assertIn('"info": "episodes", "tmdb_type": "tv"', source)


if __name__ == "__main__":
    unittest.main()
