"""Fit the medic's approved sports-bra/thong design to the trainer only."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from repair_medic_underwear import run

if __name__=='__main__':run('FitnessTrainer')
