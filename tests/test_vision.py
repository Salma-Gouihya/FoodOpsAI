
from src.vision.image_analyzer import analyze_ingredient_image

if __name__ == "__main__":
    image_path = "data/images/test_ingredients.jpg"

    result = analyze_ingredient_image(image_path)

    print("\n===== ANALYSE FOODOPS AI =====\n")
    print(result)
