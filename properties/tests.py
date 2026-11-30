from django.test import TestCase
from django.urls import reverse

from datasets.models import DatasetImport, ImportedRecord
from .models import Property


class PropertyMapTests(TestCase):
    def log_in(self):
        session = self.client.session
        session['demo_logged_in'] = True
        session.save()

    def test_map_requires_demo_login(self):
        response = self.client.get(reverse('property_map'))

        self.assertRedirects(
            response,
            reverse('login'),
            fetch_redirect_response=False,
        )

    def test_map_shows_sample_preview_when_no_boundaries_are_imported(self):
        self.log_in()

        response = self.client.get(reverse('property_map'))

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context['is_sample'])
        self.assertContains(response, 'bundled sample map preview')
        self.assertContains(response, 'P-001')
        self.assertContains(response, '<path d="M ', html=False)
        self.assertContains(response, 'href="#parcel-1"', html=False)
        self.assertContains(response, 'id="parcel-1"', html=False)

    def test_map_renders_geometry_from_an_accepted_land_import(self):
        self.log_in()
        dataset_import = DatasetImport.objects.create(
            source_department=DatasetImport.DEPARTMENT_LAND,
            original_filename='uploaded-land.geojson',
            file_format='GEOJSON',
            source_file='',
        )
        ImportedRecord.objects.create(
            dataset_import=dataset_import,
            row_number=1,
            source_department=DatasetImport.DEPARTMENT_LAND,
            accepted=True,
            original_data={
                'properties': {
                    'parcel_id': 'P-UPLOADED',
                    'owner_name': 'Sample Owner',
                    'area_sqm': 123,
                    'zone': 'Residential',
                },
                'geometry': {
                    'type': 'MultiPolygon',
                    'coordinates': [
                        [[[0, 0], [1, 0], [1, 1], [0, 0]]],
                        [[[2, 2], [3, 2], [3, 3], [2, 2]]],
                    ],
                },
            },
        )

        response = self.client.get(reverse('property_map'))

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.context['is_sample'])
        self.assertContains(response, 'P-UPLOADED')
        self.assertContains(response, 'uploaded-land.geojson')
        self.assertEqual(response.context['features'][0]['path'].count('M '), 2)
        self.assertNotContains(response, 'bundled sample map preview')

    def test_dashboard_navigation_has_working_conflict_and_map_links(self):
        self.log_in()

        response = self.client.get(reverse('dashboard'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            f'href="{reverse("conflict_dashboard")}"',
            html=False,
        )
        self.assertContains(
            response,
            f'href="{reverse("property_map")}"',
            html=False,
        )
        self.assertContains(
            response,
            f'href="{reverse("logout")}"',
            html=False,
        )

    def test_all_primary_navigation_destinations_open(self):
        self.log_in()
        destinations = (
            'dashboard',
            'property_list',
            'property_map',
            'dataset_home',
            'standardization_home',
            'harmonization_home',
            'conflict_dashboard',
        )

        for route_name in destinations:
            with self.subTest(route=route_name):
                response = self.client.get(reverse(route_name))
                self.assertEqual(response.status_code, 200)


class PropertyManagementFormTests(TestCase):
    def log_in(self):
        session = self.client.session
        session['demo_logged_in'] = True
        session.save()

    def test_add_edit_and_delete_property_forms(self):
        self.log_in()
        property_data = {
            'parcel_id': 'P-FORM-1',
            'property_name': 'Form Test Parcel',
            'owner_name': 'Initial Owner',
            'address': '10 Test Street',
            'area': '100',
            'description': 'Created in a form workflow test.',
        }

        add_page = self.client.get(reverse('add_property'))
        self.assertEqual(add_page.status_code, 200)

        response = self.client.post(
            reverse('add_property'),
            property_data,
        )
        self.assertRedirects(response, reverse('property_list'))
        property_record = Property.objects.get(parcel_id='P-FORM-1')

        edit_page = self.client.get(
            reverse('edit_property', args=[property_record.id]),
        )
        self.assertEqual(edit_page.status_code, 200)

        property_data['owner_name'] = 'Updated Owner'
        response = self.client.post(
            reverse('edit_property', args=[property_record.id]),
            property_data,
        )
        self.assertRedirects(response, reverse('property_list'))
        property_record.refresh_from_db()
        self.assertEqual(property_record.owner_name, 'Updated Owner')

        response = self.client.post(
            reverse('delete_property', args=[property_record.id]),
        )
        self.assertRedirects(response, reverse('property_list'))
        self.assertFalse(
            Property.objects.filter(pk=property_record.pk).exists(),
        )
