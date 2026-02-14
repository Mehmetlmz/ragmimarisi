#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Veteriner QA Veri Seti Augmentation Scripti
Tüm soruları analiz edip, varyasyonlar ekleyerek veri setini güçlendiriyor.
"""

import re
from collections import defaultdict

def load_qa_pairs(filename):
    """Veri dosyasından tüm Q&A çiftlerini yükle"""
    with open(filename, 'r', encoding='utf-8') as f:
        all_text = f.read()
    
    qa_pattern = r'([^?\n]+\?)\s*([^?\n]+\.)'
    matches = re.findall(qa_pattern, all_text)
    return [(q.strip(), a.strip()) for q, a in matches]

def generate_question_variations(question, answer):
    """Bir soru için varyasyonlar oluştur - SADECE UYGUN VARYASYONLAr"""
    q_lower = question.lower()
    variations = [question]  # Original
    
    # 1. SADECE AYAK SORULARINDA: Bacak varyasyonu
    if ('kaç ayak' in q_lower or 'ayak var' in q_lower) and 'bacak' not in q_lower:
        # Sadece "kaç ayak" → "kaç bacak" varyasyonu
        if 'kaç ayak' in q_lower:
            var = question.replace('kaç ayak', 'kaç bacak').replace('Kaç ayak', 'Kaç bacak')
            if var != question:
                variations.append(var)
    
    # 2. SADECE "vardır" sorularında: vardır → var
    if 'vardır' in q_lower and 'var' not in q_lower:
        var = question.replace('vardır', 'var').replace('Vardır', 'Var')
        if var != question and var not in variations:
            variations.append(var)
    
    # 3. SADECE "bulunur" sorularında: bulunur → var
    if 'bulunur' in q_lower:
        var = question.replace('bulunur', 'var').replace('Bulunur', 'Var')
        if var != question and var not in variations:
            variations.append(var)
    
    # 4. "kaç X var/vardır/bulunur" sorularında - varyasyon
    if re.search(r'kaç\s+(\w+)\s+(var|vardır|bulunur)', q_lower):
        # "X kaç Y vardır?" → "X'in/Xim kaç Y'i var?" şeklinde varyasyon
        match = re.search(r'(\w+[ei]?)\s+kaç\s+(\w+)', question)
        if match and any(animal in q_lower for animal in ['kedi', 'köpek', 'kuş']):
            for animal in ['kedi', 'köpek', 'kuş']:
                if animal in q_lower:
                    poss_forms = {
                        'kedi': 'Kedilerde',
                        'köpek': 'Köpeklerde', 
                        'kuş': 'Kuşlarda',
                    }
                    if animal in poss_forms:
                        # Vücut bölümü bul
                        body_parts = ['ayak', 'parmak', 'göz', 'kulak', 'diş', 'kanat', 'tüy', 'kemik', 'burun']
                        for part in body_parts:
                            if part in q_lower:
                                var = f"{poss_forms[animal]} kaç {part} vardır?"
                                if var != question and var not in variations:
                                    variations.append(var)
                                break
                    break
    
    return variations

def create_augmented_dataset(qa_pairs):
    """Tüm Q&A çiftleri için varyasyonlar oluştur"""
    augmented = []
    seen = set()
    
    for question, answer in qa_pairs:
        variations = generate_question_variations(question, answer)
        
        for var_q in variations:
            qa_str = f"{var_q} {answer}"
            if qa_str not in seen:
                augmented.append((var_q, answer))
                seen.add(qa_str)
    
    return augmented

def save_augmented_data(augmented_pairs, output_file):
    """Augmented veriyi dosyaya kaydet"""
    with open(output_file, 'w', encoding='utf-8') as f:
        for question, answer in augmented_pairs:
            f.write(f"{question} {answer}\n")

def main():
    print("=" * 60)
    print("VETERİNER QA VERİ SETİ AUGMENTATION")
    print("=" * 60)
    
    # Orijinal veriyi yükle
    print("\n1. Orijinal veri yükleniyor...")
    original_pairs = load_qa_pairs('hayvan_bakim_verileri.txt.txt')
    print(f"   ✓ {len(original_pairs)} Q&A çifti yüklendi")
    
    # Augmentation yap
    print("\n2. Veri augmentation yapılıyor...")
    augmented_pairs = create_augmented_dataset(original_pairs)
    print(f"   ✓ {len(augmented_pairs)} Q&A çifti oluşturuldu")
    print(f"   ✓ {len(augmented_pairs) - len(original_pairs)} yeni varyasyon eklendi")
    
    # Orijinal veri dosyasını güncelle
    print("\n3. Veri dosyası güncelleniyor...")
    
    # Yeni veryasyonları orijinal dosyanın sonuna ekle
    with open('hayvan_bakim_verileri.txt.txt', 'a', encoding='utf-8') as f:
        f.write("\n\n# === AUTOMATİK OLUŞTURULAN VARYASYONLAR ===\n\n")
        for question, answer in augmented_pairs:
            if (question, answer) not in original_pairs:  # Sadece yenileri ekle
                f.write(f"{question} {answer}\n")
    
    print(f"   ✓ Dosya güncellendi: hayvan_bakim_verileri.txt.txt")
    
    # Sonuçları göster
    print("\n" + "=" * 60)
    print("AUGMENTATION ÖZETI")
    print("=" * 60)
    print(f"Orijinal Q&A: {len(original_pairs)}")
    print(f"Toplam Q&A (augmented): {len(augmented_pairs)}")
    print(f"Eklenen varyasyonlar: {len(augmented_pairs) - len(original_pairs)}")
    print(f"Artış oranı: {((len(augmented_pairs) - len(original_pairs)) / len(original_pairs) * 100):.1f}%")
    
    # Örnek varyasyonları göster
    print("\n" + "=" * 60)
    print("ÖRNEK VARYASYONLAR")
    print("=" * 60)
    
    sample_count = 0
    for orig_q, orig_a in original_pairs[:10]:
        variations = generate_question_variations(orig_q, orig_a)
        if len(variations) > 1:
            print(f"\nOrijinal: {orig_q}")
            print(f"Cevap: {orig_a}")
            for i, var in enumerate(variations[1:], 1):
                print(f"  Varyasyon {i}: {var}")
            sample_count += 1
            if sample_count >= 5:
                break
    
    print("\n✅ Veri augmentation tamamlandı!")
    print("💡 Web_chatbot.py sunucusunu yeniden başlat.")

if __name__ == '__main__':
    main()
