
from PIL import Image, ImageDraw, ImageFont
import os

def create_ttrust_logo():
    """Créer le logo Ttrust principal"""
    size = 200
    img = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    
    # Fond avec dégradé bleu corporate
    for y in range(size):
        progress = y / size
        r = int(20 + (59 - 20) * progress)
        g = int(30 + (130 - 30) * progress)
        b = int(60 + (246 - 60) * progress)
        color = (r, g, b, 255)
        draw.rectangle([(0, y), (size, y+1)], fill=color)
    
    # Cercle principal
    margin = 20
    circle_pos = (margin, margin, size - margin, size - margin)
    draw.ellipse(circle_pos, fill=(15, 23, 42, 255), outline=(255, 215, 0, 255), width=4)
    
    # Logo "T" doré au centre
    center_x, center_y = size // 2, size // 2
    t_size = size // 3
    line_width = 8
    
    # Barre horizontale du T
    bar_top = center_y - t_size // 2
    horizontal_bar = (center_x - t_size // 2, bar_top,
                     center_x + t_size // 2, bar_top + line_width)
    draw.rectangle(horizontal_bar, fill=(255, 215, 0, 255))
    
    # Barre verticale du T
    vertical_bar = (center_x - line_width // 2, bar_top,
                   center_x + line_width // 2, center_y + t_size // 2)
    draw.rectangle(vertical_bar, fill=(255, 215, 0, 255))
    
    # Sauvegarder
    os.makedirs('static', exist_ok=True)
    img.save('static/ttrust.png', 'PNG')
    print("✅ Logo Ttrust créé: static/ttrust.png")

if __name__ == "__main__":
    create_ttrust_logo()
