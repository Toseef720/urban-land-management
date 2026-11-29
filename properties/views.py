import json
import math
from pathlib import Path

from django.conf import settings
from django.shortcuts import render, redirect

from datasets.models import DatasetImport, ImportedRecord

from .models import Property
from .forms import PropertyForm


def _geometry_rings(geometry):
    if not isinstance(geometry, dict):
        return []

    coordinates = geometry.get('coordinates')
    if geometry.get('type') == 'Polygon':
        polygons = [coordinates]
    elif geometry.get('type') == 'MultiPolygon':
        polygons = coordinates
    else:
        return []

    rings = []
    if not isinstance(polygons, list):
        return rings

    for polygon in polygons:
        if not isinstance(polygon, list):
            continue
        for ring in polygon:
            if not isinstance(ring, list):
                continue
            points = []
            for position in ring:
                if not isinstance(position, (list, tuple)) or len(position) < 2:
                    continue
                longitude, latitude = position[:2]
                if (
                    isinstance(longitude, bool)
                    or isinstance(latitude, bool)
                    or not isinstance(longitude, (int, float))
                    or not isinstance(latitude, (int, float))
                    or not math.isfinite(longitude)
                    or not math.isfinite(latitude)
                ):
                    continue
                points.append((float(longitude), float(latitude)))
            if len(points) >= 3:
                rings.append(points)
    return rings


def _property_map_features():
    records = ImportedRecord.objects.filter(
        source_department=DatasetImport.DEPARTMENT_LAND,
        accepted=True,
    ).select_related('dataset_import').order_by(
        'dataset_import__uploaded_at',
        'row_number',
    )
    features = []
    for record in records:
        original_data = record.original_data
        if not isinstance(original_data, dict):
            continue
        properties = original_data.get('properties')
        properties = properties if isinstance(properties, dict) else {}
        rings = _geometry_rings(original_data.get('geometry'))
        if rings:
            features.append({
                'parcel_id': properties.get('parcel_id') or 'Unknown parcel',
                'owner_name': properties.get('owner_name') or 'Not provided',
                'area_sqm': properties.get('area_sqm'),
                'zone': properties.get('zone') or 'Not provided',
                'source': record.dataset_import.original_filename,
                'rings': rings,
            })

    is_sample = not features
    if is_sample:
        sample_path = (
            Path(settings.BASE_DIR)
            / 'datasets'
            / 'sample_data'
            / 'land_parcels.geojson'
        )
        with sample_path.open(encoding='utf-8') as sample_file:
            sample_data = json.load(sample_file)
        for feature in sample_data.get('features', []):
            properties = feature.get('properties')
            if not isinstance(properties, dict):
                continue
            parcel_id = properties.get('parcel_id')
            owner_name = properties.get('owner_name')
            if not parcel_id or not owner_name:
                continue
            rings = _geometry_rings(feature.get('geometry'))
            if rings:
                features.append({
                    'parcel_id': parcel_id,
                    'owner_name': owner_name,
                    'area_sqm': properties.get('area_sqm'),
                    'zone': properties.get('zone') or 'Not provided',
                    'source': 'Sample GeoJSON',
                    'rings': rings,
                })

    all_points = [
        point
        for feature in features
        for ring in feature['rings']
        for point in ring
    ]
    if not all_points:
        return [], is_sample

    min_x = min(point[0] for point in all_points)
    max_x = max(point[0] for point in all_points)
    min_y = min(point[1] for point in all_points)
    max_y = max(point[1] for point in all_points)
    width, height, padding = 1000, 560, 36
    span_x = max(max_x - min_x, 1e-9)
    span_y = max(max_y - min_y, 1e-9)
    scale = min(
        (width - 2 * padding) / span_x,
        (height - 2 * padding) / span_y,
    )
    offset_x = (width - span_x * scale) / 2
    offset_y = (height - span_y * scale) / 2

    for feature in features:
        ring_paths = []
        for ring in feature.pop('rings'):
            commands = []
            for index, (longitude, latitude) in enumerate(ring):
                x = offset_x + (longitude - min_x) * scale
                y = offset_y + (max_y - latitude) * scale
                commands.append(
                    f'{"M" if index == 0 else "L"} {x:.2f} {y:.2f}'
                )
            commands.append('Z')
            ring_paths.append(' '.join(commands))
        feature['path'] = ' '.join(ring_paths)

    return features, is_sample


def property_list(request):
    if not request.session.get('demo_logged_in'):
        return redirect('login')
    properties = Property.objects.all().order_by('-created_at')
    return render(request, 'properties/property_list.html', {
        'properties': properties
    })


def property_map(request):
    if not request.session.get('demo_logged_in'):
        return redirect('login')
    features, is_sample = _property_map_features()
    return render(request, 'properties/property_map.html', {
        'features': features,
        'is_sample': is_sample,
    })


def add_property(request):
    if not request.session.get('demo_logged_in'):
        return redirect('login')
    if request.method == 'POST':
        form = PropertyForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()
            return redirect('property_list')
    else:
        form = PropertyForm()
    return render(request, 'properties/add_property.html', {
        'form': form
    })


def edit_property(request, property_id):
    if not request.session.get('demo_logged_in'):
        return redirect('login')
    property = Property.objects.get(id=property_id)
    if request.method == 'POST':
        form = PropertyForm(
            request.POST,
            request.FILES,
            instance=property
        )
        if form.is_valid():
            form.save()
            return redirect('property_list')
    else:
        form = PropertyForm(instance=property)
    return render(request, 'properties/edit_property.html', {
        'form': form,
        'property': property
    })


def delete_property(request, property_id):
    if not request.session.get('demo_logged_in'):
        return redirect('login')
    if request.method == 'POST':
        property = Property.objects.get(id=property_id)
        property.delete()
    return redirect('property_list')