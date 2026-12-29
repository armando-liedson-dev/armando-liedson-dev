#!/usr/bin/env python3
"""Stops the snake animation for visitors who prefer reduced motion."""
from pathlib import Path
rule = '<style>@media (prefers-reduced-motion:reduce){*{animation:none!important}}</style>'
for f in (Path(__file__).resolve().parent.parent / 'assets/generated').glob('snake-*.svg'):
    s = f.read_text()
    if rule not in s: f.write_text(s.replace('</svg>', rule + '</svg>'))
