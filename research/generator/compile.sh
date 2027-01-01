set -e
c++ -O3 -std=c++17 -ffast-math -fPIC -shared flow.cpp -o flow.so
