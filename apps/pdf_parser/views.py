import json
import logging
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from apps.core.models import PDFDocument, ExtractedPattern
from .pdf_parser import parse_pdf_full, save_to_db

logger = logging.getLogger(__name__)


@csrf_exempt
@require_http_methods(["POST"])
def upload_pdf(request):
    if 'pdf_file' not in request.FILES:
        return JsonResponse({'error': 'No file'}, status=400)
    
    f = request.FILES['pdf_file']
    if not f.name.lower().endswith('.pdf'):
        return JsonResponse({'error': 'PDF only'}, status=400)

    pdf_doc = PDFDocument.objects.create(name=f.name, file=f)
    try:
        result = parse_pdf_full(pdf_doc.file.path)
        saved = save_to_db(pdf_doc, result)
        return JsonResponse({
            'success': True,
            'id': pdf_doc.id,
            'name': pdf_doc.name,
            'patterns': saved,
            'stats': result['stats'],
            'bullish': len([p for p in result['patterns'] + result['visual_patterns'] if p['type'] == 'bullish']),
            'bearish': len([p for p in result['patterns'] + result['visual_patterns'] if p['type'] == 'bearish']),
            'visual': len(result['visual_patterns']),
        })
    except Exception as e:
        logger.error(f"PDF error: {e}")
        pdf_doc.delete()
        return JsonResponse({'error': str(e)}, status=500)


def list_pdfs(request):
    docs = list(PDFDocument.objects.values('id', 'name', 'pattern_count', 'image_count', 'processed', 'uploaded_at'))
    for d in docs:
        d['uploaded_at'] = d['uploaded_at'].strftime('%Y-%m-%d %H:%M')
    return JsonResponse({'documents': docs})


@require_http_methods(["DELETE"])
def delete_pdf(request, doc_id):
    try:
        PDFDocument.objects.get(id=doc_id).delete()
        return JsonResponse({'success': True})
    except PDFDocument.DoesNotExist:
        return JsonResponse({'error': 'Not found'}, status=404)
