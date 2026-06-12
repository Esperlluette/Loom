import sys

from .runner import main

# Chemin de motor.yaml optionnel en argument ; sinon valeur par défaut (racine projet).
main(*sys.argv[1:2])
