# Installation

Netbox Optical is a set of [custom scripts](https://netboxlabs.com/docs/netbox/customization/custom-scripts/)
that create its custom fields. It needs NetBox 4.7 or later.

1. In NetBox, go to **Customization > Scripts** and add `netbox_optical_setup.py` from this
   repository, or upload it through the REST API with a token that may add script modules:

    ```sh
    curl -H "Authorization: Token $NETBOX_TOKEN" -F "file=@netbox_optical_setup.py" \
        "$NETBOX_URL/api/extras/scripts/upload/"
    ```

2. Run **Create Optical Networking Custom Fields** (`CreateCustomFieldsScript`). It creates the
   "Optical fiber types" choice set and the custom fields in the "Optical Settings" group, and
   skips any field that already exists.

**Update Optical Networking Custom Fields** brings existing fields up to date with the script
(and creates any that are missing). **Remove Optical Networking Custom Fields** deletes them,
with their values, and the choice set.

## Testing

[`tests/netbox_integration.py`](https://github.com/eronlloyd/netbox-optical/blob/main/tests/netbox_integration.py)
uploads and runs the scripts in a NetBox and checks the fields against
[ictdesigntools](https://github.com/eronlloyd/ictdesigntools). Run it only against a throwaway
NetBox: it creates and removes custom fields, a site, devices and a cable. CI runs it in
Docker against NetBox 4.7.7 and the latest image (`.github/workflows/netbox.yml`).
