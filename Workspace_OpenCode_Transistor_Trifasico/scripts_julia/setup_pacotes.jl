# Setup de pacotes Julia para o workspace Transistor Trifásico Bio-Inspirado
using Pkg
pkgs = ["DifferentialEquations", "FFTW", "Optim", "Plots", "CSV", "DataFrames"]
Pkg.add(pkgs)
Pkg.status()
