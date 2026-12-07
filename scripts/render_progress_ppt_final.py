"""Actual final PPTX rendering using PowerPoint, including original last image."""
from pathlib import Path
import win32com.client
ROOT=Path(__file__).resolve().parents[1];BASE=ROOT/'docs/presentation';OUT=BASE/'progress-20261110/verification'
app=win32com.client.DispatchEx('PowerPoint.Application')
deck=None
try:
    deck=app.Presentations.Open(str(BASE/'海温智测-11月进展汇报.pptx'),ReadOnly=True,Untitled=False,WithWindow=False)
    assert deck.Slides.Count==10
    for i in range(1,11):deck.Slides(i).Export(str(OUT/f'ppt-final-{i:02}.png'),'PNG',1920,1080)
    print('Final PPTX rendered: 10 slides, including exact original research image.')
finally:
    if deck is not None:deck.Close()
    app.Quit()
