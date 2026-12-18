"""Optical networking custom fields for NetBox 4.7: fiber type, attenuation and loss on cables,
loss on front and rear ports, and transceiver power and wavelength on interfaces.

Upload this file under Customization > Scripts, or put it in NetBox's ``SCRIPTS_ROOT``, then run
"Create Optical Networking Custom Fields".
"""

from django.contrib.contenttypes.models import ContentType
from extras.choices import CustomFieldTypeChoices
from extras.models import CustomField, CustomFieldChoiceSet
from extras.scripts import Script

name = 'Netbox Optical Setup (0.9)'

GROUP = 'Optical Settings'
CHOICE_SET = 'Optical fiber types'

# The fiber categories of ITU-T G.651.1 to G.657 (G.657 08/2024 merged B2 into A2) and
# ISO/IEC 11801-1 multimode OM1 to OM5, named as ictdesigntools.optical.media names them
# (without its "ITU-T " prefix). Based on the FOA (https://www.thefoa.org/tech/smf.htm) and the
# OTT CONA and CONE manuals.
FIBER_TYPES = (
    'G.651.1',
    'G.652.B', 'G.652.D',
    'G.653.A', 'G.653.B',
    'G.654.A', 'G.654.B', 'G.654.C', 'G.654.D', 'G.654.E',
    'G.655.C', 'G.655.D', 'G.655.E',
    'G.656',
    'G.657.A1', 'G.657.A2', 'G.657.B3',
    'OM1', 'OM2', 'OM3', 'OM4', 'OM5',
)

CABLE = ('dcim', 'cable')
PORTS = (('dcim', 'frontport'), ('dcim', 'rearport'))
INTERFACE = ('dcim', 'interface')
DECIMAL = CustomFieldTypeChoices.TYPE_DECIMAL

# Losses are negative dB, from 0 down to -60 dB (a millionth of the power). Wavelengths run
# from 850 nm (multimode) to 1676 nm (the end of the U-band).
FIELDS = (
    dict(name='fiber_type', label='Fiber Type', type=CustomFieldTypeChoices.TYPE_SELECT,
         description='The ITU-T or ISO/IEC fiber category of the cable.',
         object_types=(CABLE,), default='G.652.D'),
    dict(name='attenuation_coeff', label='Attn Coeff', type=DECIMAL,
         description='The attenuation coefficient of the cable, in dB per km.',
         object_types=(CABLE,), default=0.4, validation_minimum=0),
    dict(name='power_loss', label='Pwr Loss', type=DECIMAL,
         description="The overall power loss on the fiber across the cable's length, in dB.",
         object_types=(CABLE,), validation_minimum=-60, validation_maximum=0),
    dict(name='attenuator_loss', label='Attn Loss', type=DECIMAL,
         description='The intentionally-added optical loss on this port from a fixed or '
                     'variable attenuator, in dB.',
         object_types=PORTS, validation_minimum=-60, validation_maximum=0),
    dict(name='insertion_loss', label='Ins Loss', type=DECIMAL,
         description='The optical loss caused by passing through the port, in dB.',
         object_types=PORTS, validation_minimum=-60, validation_maximum=0),
    dict(name='return_loss', label='Rtn Loss', type=DECIMAL,
         description='The optical loss from reflection at the port, in dB.',
         object_types=PORTS, validation_minimum=-60, validation_maximum=0),
    dict(name='max_tx_power', label='Max TX Pwr', type=DECIMAL,
         description='The maximum transmission power of the transceiver, in dBm.',
         object_types=(INTERFACE,)),
    dict(name='min_tx_power', label='Min TX Pwr', type=DECIMAL,
         description='The minimum transmission power of the transceiver, in dBm.',
         object_types=(INTERFACE,)),
    dict(name='rx_overload', label='RX Ovld', type=DECIMAL,
         description='The overload power threshold of the transceiver, in dBm.',
         object_types=(INTERFACE,)),
    dict(name='rx_sensitivity', label='RX Sen', type=DECIMAL,
         description='The sensitivity power threshold of the transceiver, in dBm.',
         object_types=(INTERFACE,)),
    dict(name='tx_wavelength', label='TX Wave', type=DECIMAL,
         description='The specific TX wavelength of the transceiver, in nm.',
         object_types=(INTERFACE,), validation_minimum=850, validation_maximum=1676),
    dict(name='rx_wavelength', label='RX Wave', type=DECIMAL,
         description='The specific RX wavelength of the transceiver, in nm.',
         object_types=(INTERFACE,), validation_minimum=850, validation_maximum=1676),
)


def get_optical_fields():
    return CustomField.objects.filter(group_name=GROUP)


def fiber_types():
    """The fiber type choice set, made or brought up to date."""
    choices, _ = CustomFieldChoiceSet.objects.get_or_create(name=CHOICE_SET)
    choices.description = 'Fiber categories for the fiber_type custom field'
    choices.extra_choices = [[t, t] for t in FIBER_TYPES]
    choices.full_clean()
    choices.save()
    return choices


def apply(field, spec, choices):
    """Set ``field`` to ``spec``, validate and save it."""
    for key, value in spec.items():
        if key != 'object_types':
            setattr(field, key, value)
    field.group_name = GROUP
    if field.type == CustomFieldTypeChoices.TYPE_SELECT:
        field.choice_set = choices
    field.full_clean()
    field.save()
    field.object_types.set([ContentType.objects.get_by_natural_key(*t)
                            for t in spec['object_types']])


class CreateCustomFieldsScript(Script):

    class Meta:
        name = 'Create Optical Networking Custom Fields'
        description = 'Creates the optical networking custom fields'
        commit_default = True

    def run(self, data, commit):
        choices = fiber_types()
        for spec in FIELDS:
            if CustomField.objects.filter(name=spec['name']).exists():
                self.log_warning(f"{spec['name']} custom field already exists")
                continue
            apply(CustomField(), spec, choices)
            self.log_info(f"{spec['name']} custom field created")
        self.log_success('Generation of custom fields complete')


class UpdateCustomFieldsScript(Script):

    class Meta:
        name = 'Update Optical Networking Custom Fields'
        description = 'Updates the optical networking custom fields, creating any that are missing'
        commit_default = False

    def run(self, data, commit):
        choices = fiber_types()
        for spec in FIELDS:
            field = CustomField.objects.filter(name=spec['name']).first() or CustomField()
            apply(field, spec, choices)
            self.log_info(f"{spec['name']} custom field updated")
        self.log_success('All optical fields updated')


class RemoveCustomFieldsScript(Script):

    class Meta:
        name = 'Remove Optical Networking Custom Fields'
        description = 'Removes the optical networking custom fields'
        commit_default = False

    def run(self, data, commit):
        for field in get_optical_fields():
            field.delete()
            self.log_info(f'{field.name} removed')
        CustomFieldChoiceSet.objects.filter(name=CHOICE_SET).delete()
        self.log_success('All optical fields removed')


script_order = (
    CreateCustomFieldsScript,
    UpdateCustomFieldsScript,
    RemoveCustomFieldsScript,
)
