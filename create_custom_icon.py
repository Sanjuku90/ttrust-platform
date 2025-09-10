
from PIL import Image, ImageDraw, ImageEnhance
import os

def process_custom_icon(input_path, size, output_path):
    """Traiter une image personnalisée pour créer une icône de taille spécifique"""
    try:
        # Ouvrir l'image source
        img = Image.open(input_path)
        
        # Convertir en RGBA si nécessaire
        if img.mode != 'RGBA':
            img = img.convert('RGBA')
        
        # Redimensionner en gardant les proportions
        img.thumbnail((size, size), Image.Resampling.LANCZOS)
        
        # Créer une nouvelle image carrée avec fond transparent
        icon = Image.new('RGBA', (size, size), (0, 0, 0, 0))
        
        # Centrer l'image redimensionnée
        x = (size - img.width) // 2
        y = (size - img.height) // 2
        icon.paste(img, (x, y), img)
        
        # Améliorer la netteté pour les petites tailles
        if size <= 96:
            enhancer = ImageEnhance.Sharpness(icon)
            icon = enhancer.enhance(1.2)
        
        # Sauvegarder
        icon.save(output_path, 'PNG', optimize=True)
        print(f"✅ Icône créée: {output_path} ({size}x{size})")
        
    except Exception as e:
        print(f"❌ Erreur lors de la création de l'icône {size}x{size}: {e}")

def create_favicon_from_image(input_path):
    """Créer un favicon à partir de l'image personnalisée"""
    try:
        sizes = [16, 32, 48]
        images = []
        
        for size in sizes:
            img = Image.open(input_path)
            if img.mode != 'RGBA':
                img = img.convert('RGBA')
            
            # Redimensionner
            img.thumbnail((size, size), Image.Resampling.LANCZOS)
            
            # Créer une image carrée
            icon = Image.new('RGBA', (size, size), (0, 0, 0, 0))
            x = (size - img.width) // 2
            y = (size - img.height) // 2
            icon.paste(img, (x, y), img)
            
            images.append(icon)
        
        # Sauvegarder le favicon
        images[0].save('static/favicon.ico', format='ICO', sizes=[(16, 16), (32, 32), (48, 48)])
        print("✅ Favicon personnalisé créé: static/favicon.ico")
        
    except Exception as e:
        print(f"❌ Erreur lors de la création du favicon: {e}")

def main():
    """Créer toutes les icônes PWA à partir de l'image personnalisée"""
    input_image = "attached_assets/IMG_1269_1753422367417.jpeg"
    
    if not os.path.exists(input_image):
        print(f"❌ Image source introuvable: {input_image}")
        return
    
    print("🎨 Création des icônes PWA personnalisées...")
    
    # Créer le dossier icons s'il n'existe pas
    os.makedirs('static/icons', exist_ok=True)
    
    # Tailles d'icônes PWA standard
    sizes = [16, 32, 72, 96, 128, 144, 152, 192, 384, 512]
    
    for size in sizes:
        output_path = f'static/icons/icon-{size}x{size}.png'
        process_custom_icon(input_image, size, output_path)
    
    # Créer le favicon personnalisé
    create_favicon_from_image(input_image)
    
    # Créer aussi une version logo pour l'interface
    try:
        img = Image.open(input_image)
        if img.mode != 'RGBA':
            img = img.convert('RGBA')
        
        # Créer une version 200x200 pour le logo principal
        img.thumbnail((200, 200), Image.Resampling.LANCZOS)
        logo = Image.new('RGBA', (200, 200), (0, 0, 0, 0))
        x = (200 - img.width) // 2
        y = (200 - img.height) // 2
        logo.paste(img, (x, y), img)
        
        logo.save('static/ttrust.png', 'PNG', optimize=True)
        print("✅ Logo principal mis à jour: static/ttrust.png")
        
    except Exception as e:
        print(f"❌ Erreur lors de la création du logo: {e}")
    
    print("\n🎉 Icônes personnalisées créées avec succès!")
    print("📱 Votre image est maintenant utilisée comme icône de l'application!")

if __name__ == "__main__":
    main()
