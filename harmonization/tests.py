from django.test import TestCase
from django.urls import reverse

from datasets.models import DatasetImport, ImportedRecord
from properties.models import Property
from standardization.models import StandardizationResult

from .models import HarmonizedRecord


class ManualMatchWorkflowTests(TestCase):
    def setUp(self):
        session = self.client.session
        session['demo_logged_in'] = True
        session.save()

        self.property = Property.objects.create(
            parcel_id='P-MATCH-1',
            property_name='Matching Test Parcel',
            owner_name='Test Owner',
            address='1 Test Street',
            area=100,
        )
        dataset_import = DatasetImport.objects.create(
            source_department=DatasetImport.DEPARTMENT_TAX,
            original_filename='match-test.csv',
            file_format='CSV',
            source_file='',
        )
        source_record = ImportedRecord.objects.create(
            dataset_import=dataset_import,
            row_number=1,
            source_department=DatasetImport.DEPARTMENT_TAX,
            accepted=True,
            original_data={'property_no': 'T-1'},
        )
        result = StandardizationResult.objects.create(
            source_record=source_record,
            standardized_data={
                'property_id': 'T-1',
                'person_name': 'Test Owner',
                'address': '1 Test Street',
            },
            is_valid=True,
        )
        self.record = HarmonizedRecord.objects.create(
            standardization_result=result,
            match_status=HarmonizedRecord.STATUS_UNMATCHED,
        )

    def test_unmatched_record_links_to_manual_match_form_and_saves(self):
        unmatched_response = self.client.get(reverse('unmatched_records'))

        self.assertEqual(unmatched_response.status_code, 200)
        self.assertContains(
            unmatched_response,
            f'href="{reverse("unmatched_record_detail", args=[self.record.id])}"',
            html=False,
        )

        detail_response = self.client.get(
            reverse('unmatched_record_detail', args=[self.record.id]),
        )
        self.assertEqual(detail_response.status_code, 200)
        self.assertContains(
            detail_response,
            f'href="{reverse("manual_match", args=[self.record.id])}"',
            html=False,
        )

        form_response = self.client.get(
            reverse('manual_match', args=[self.record.id]),
        )
        self.assertEqual(form_response.status_code, 200)
        self.assertContains(form_response, 'name="property"')

        response = self.client.post(
            reverse('manual_match', args=[self.record.id]),
            {'property': self.property.id},
        )

        self.assertRedirects(response, reverse('unmatched_records'))
        self.record.refresh_from_db()
        self.assertEqual(self.record.match_status, HarmonizedRecord.STATUS_MATCHED)
        self.assertEqual(self.record.property_id, self.property.id)
