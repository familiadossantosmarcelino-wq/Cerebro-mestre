"""Insere figuras (fotos/desenhos de peças) no fim da aba Referências de um plano já gerado.

Uso:
    python3 inserir_figuras.py plano.xlsx figura1.png "Título 1" [figura2.png "Título 2" ...]

Não cria abas nem colunas (layout do Sankhya continua igual): as figuras ficam
abaixo do último conteúdo da aba Referências, uma embaixo da outra.
"""
import sys
from openpyxl import load_workbook
from openpyxl.drawing.image import Image as XLImage
from openpyxl.styles import Font
from openpyxl.worksheet.pagebreak import Break
from PIL import Image as PILImage

LARGURA_MAX = 620   # px na planilha
ALT_LINHA_PX = 20   # altura padrão aproximada de uma linha (15 pt)


def main(xlsx, pares):
    wb = load_workbook(xlsx)
    ws = wb["Referências"]
    r = ws.max_row + 3
    ws.cell(r, 1, "Figuras das peças (Manual do fabricante)").font = Font(bold=True, size=12, color="1F3864")
    r += 2
    for caminho, titulo in pares:
        w, h = PILImage.open(caminho).size
        esc = min(1.0, LARGURA_MAX / w)
        img = XLImage(caminho)
        img.width, img.height = int(w * esc), int(h * esc)
        ws.row_breaks.append(Break(id=r - 1))  # cada figura começa em página nova (PDF/impressão)
        ws.cell(r, 1, titulo).font = Font(bold=True, size=10)
        r += 1
        img.anchor = f"A{r}"
        ws.add_image(img)
        r += int(img.height / ALT_LINHA_PX) + 3
    wb.save(xlsx)
    print(f"{xlsx}: {len(pares)} figura(s) inserida(s) na aba Referências")


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) < 3 or len(a[1:]) % 2:
        sys.exit(__doc__)
    main(a[0], list(zip(a[1::2], a[2::2])))
