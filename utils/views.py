"""
File Upload Utility View
Handles secure file uploads for documents and images
"""
from rest_framework import status, permissions
from rest_framework.response import Response
from rest_framework.views import APIView
from django.core.files.storage import default_storage
from django.conf import settings
import os
import uuid


class FileUploadView(APIView):
    """
    POST /api/upload
    Upload files (documents/images) with validation
    """
    permission_classes = [permissions.IsAuthenticated]
    
    # File type configuration
    ALLOWED_DOCUMENT_TYPES = ['.pdf', '.doc', '.docx', '.jpg', '.jpeg', '.png']
    ALLOWED_IMAGE_TYPES = ['.jpg', '.jpeg', '.png', '.webp']
    MAX_DOCUMENT_SIZE = 5 * 1024 * 1024  # 5MB
    MAX_IMAGE_SIZE = 2 * 1024 * 1024  # 2MB
    
    def post(self, request):
        # Get file from request
        if 'file' not in request.FILES:
            return Response({
                'success': False,
                'message': 'No file provided'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        file = request.FILES['file']
        file_type = request.data.get('type', 'image')  # 'document', 'image', 'profile'
        
        # Get file extension
        file_name = file.name
        file_ext = os.path.splitext(file_name)[1].lower()
        
        # Validate file type
        if file_type == 'document':
            if file_ext not in self.ALLOWED_DOCUMENT_TYPES:
                return Response({
                    'success': False,
                    'message': f'Invalid document type. Allowed: {", ".join(self.ALLOWED_DOCUMENT_TYPES)}'
                }, status=status.HTTP_400_BAD_REQUEST)
            
            max_size = self.MAX_DOCUMENT_SIZE
            upload_dir = 'documents'
        else:  # image or profile
            if file_ext not in self.ALLOWED_IMAGE_TYPES:
                return Response({
                    'success': False,
                    'message': f'Invalid image type. Allowed: {", ".join(self.ALLOWED_IMAGE_TYPES)}'
                }, status=status.HTTP_400_BAD_REQUEST)
            
            max_size = self.MAX_IMAGE_SIZE
            upload_dir = 'images' if file_type == 'image' else 'profiles'
        
        # Validate file size
        if file.size > max_size:
            max_size_mb = max_size / (1024 * 1024)
            return Response({
                'success': False,
                'message': f'File size exceeds maximum of {max_size_mb}MB'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # Generate unique filename
        unique_filename = f"{uuid.uuid4().hex}{file_ext}"
        file_path = os.path.join(upload_dir, unique_filename)
        
        # Save file
        try:
            saved_path = default_storage.save(file_path, file)
            file_url = request.build_absolute_uri(settings.MEDIA_URL + saved_path)
            
            return Response({
                'success': True,
                'message': 'File uploaded successfully',
                'url': file_url,
                'filename': unique_filename,
                'size': file.size
            }, status=status.HTTP_201_CREATED)
            
        except Exception as e:
            return Response({
                'success': False,
                'message': f'File upload failed: {str(e)}'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
