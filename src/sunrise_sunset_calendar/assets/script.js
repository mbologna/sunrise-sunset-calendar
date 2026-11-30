// The page's strings, in a JSON block: the Content-Security-Policy allows no inline script
const STRINGS = JSON.parse(document.getElementById('strings').textContent);
// Each zone of the tz database: [name, country code, latitude, longitude of the place it is named after]
const ZONES = JSON.parse(document.getElementById('zones').textContent);

// The zone of a place: among its country's zones, the one named after the nearest place. A country
// with one zone gets it wherever the place is; without a country, the nearest zone anywhere.
function nearestZone(lat, lon, country) {
    const own = ZONES.filter(zone => zone[1] === country);
    const radians = Math.PI / 180;
    let best = null;
    let bestDistance = Infinity;
    for (const [name, , zoneLat, zoneLon] of own.length ? own : ZONES) {
        // Haversine, without the constant factors: only the order matters
        const a = Math.sin((zoneLat - lat) * radians / 2) ** 2
            + Math.cos(lat * radians) * Math.cos(zoneLat * radians) * Math.sin((zoneLon - lon) * radians / 2) ** 2;
        if (a < bestDistance) {
            best = name;
            bestDistance = a;
        }
    }
    return best;
}

function selectZone(lat, lon, country) {
    const select = document.getElementById('zone');
    const name = nearestZone(parseFloat(lat), parseFloat(lon), country ? country.toUpperCase() : null);
    if (name && [...select.options].some(option => option.value === name)) {
        select.value = name;
    }
}

function showAddressSearch() {
    const searchDiv = document.getElementById('address-search');
    searchDiv.hidden = !searchDiv.hidden;
}

// Address lookups go from the browser straight to OpenStreetMap Nominatim
// (https://operations.osmfoundation.org/policies/nominatim/), so the server
// relays nothing to third parties for unauthenticated visitors.
const NOMINATIM = 'https://nominatim.openstreetmap.org/';

async function nominatim(endpoint, params) {
    const response = await fetch(NOMINATIM + endpoint + '?' + new URLSearchParams({ ...params, format: 'json' }));
    if (!response.ok) {
        throw new Error('Nominatim returned ' + response.status);
    }
    return response.json();
}

async function geocodeAddress() {
    const address = document.getElementById('address-input').value;
    const status = document.getElementById('geocode-status');

    if (!address) {
        status.className = 'error';
        status.textContent = STRINGS.enter_address;
        return;
    }

    status.className = '';
    status.style.display = 'block';
    status.textContent = STRINGS.searching;

    try {
        const [place] = await nominatim('search', { q: address, limit: 1, addressdetails: 1 });

        if (place) {
            document.getElementById('lat').value = parseFloat(place.lat).toFixed(6);
            document.getElementById('lon').value = parseFloat(place.lon).toFixed(6);
            document.getElementById('location').value = place.display_name.split(',')[0];
            selectZone(place.lat, place.lon, (place.address || {}).country_code);

            status.className = 'success';
            status.textContent = STRINGS.found + place.display_name;
        } else {
            status.className = 'error';
            status.textContent = STRINGS.not_found;
        }
    } catch (error) {
        status.className = 'error';
        status.textContent = STRINGS.search_error;
    }
}

async function reverseGeocode() {
    const lat = document.getElementById('lat').value;
    const lon = document.getElementById('lon').value;
    const locationField = document.getElementById('location');

    if (!lat || !lon) {
        return;
    }
    // The nearest zone at once; the country, once known, narrows it to the right side of a border
    selectZone(lat, lon, null);

    try {
        const data = await nominatim('reverse', { lat, lon, zoom: 10 });
        // Typing a latitude, then a longitude, asks twice: only the answer for the current place counts
        if (document.getElementById('lat').value !== lat || document.getElementById('lon').value !== lon) {
            return;
        }
        const a = data.address || {};
        selectZone(lat, lon, a.country_code);
        if (locationField.value) {
            return;
        }
        const name = [a.city || a.town || a.village || a.municipality, a.state || a.province]
            .filter(Boolean)
            .join(', ') || data.display_name;

        if (name) {
            locationField.value = name;
            locationField.placeholder = name;
        }
    } catch (error) {
        // Silently fail
    }
}

function getLocation() {
    const status = document.getElementById('location-status');
    status.className = '';
    status.style.display = 'none';

    if (!navigator.geolocation) {
        status.className = 'error';
        status.textContent = STRINGS.no_geolocation;
        status.style.display = 'block';
        return;
    }

    navigator.geolocation.getCurrentPosition(
        function (position) {
            document.getElementById('lat').value = Math.round(position.coords.latitude * 1000000) / 1000000;
            document.getElementById('lon').value = Math.round(position.coords.longitude * 1000000) / 1000000;

            status.className = 'success';
            status.textContent = STRINGS.located;
            status.style.display = 'block';

            reverseGeocode();
        },
        function (error) {
            status.className = 'error';
            let message = STRINGS.locate_failed;
            switch (error.code) {
                case error.PERMISSION_DENIED:
                    message += STRINGS.permission_denied;
                    break;
                case error.POSITION_UNAVAILABLE:
                    message += STRINGS.unavailable;
                    break;
                case error.TIMEOUT:
                    message += STRINGS.timeout;
                    break;
                default:
                    message += error.message;
            }
            status.textContent = message;
            status.style.display = 'block';
        },
        { enableHighAccuracy: true }
    );
}

function validateForm() {
    const civil = document.getElementById('civil').checked;
    const nautical = document.getElementById('nautical').checked;
    const astro = document.getElementById('astro').checked;
    const daynight = document.getElementById('daynight').checked;
    const moon = document.getElementById('moon').checked;
    const photo = document.getElementById('photo').checked;

    if (!civil && !nautical && !astro && !daynight && !moon && !photo) {
        alert(STRINGS.select_type);
        return false;
    }

    return true;
}

function copyToClipboard(elementId, button) {
    const text = document.getElementById(elementId).textContent;

    navigator.clipboard.writeText(text).then(
        function () {
            const originalText = button.textContent;
            button.textContent = STRINGS.copied;
            button.style.background = '#28a745';

            setTimeout(function () {
                button.textContent = originalText;
                button.style.background = '';
            }, 2000);
        },
        function (err) {
            alert(STRINGS.copy_failed + err);
        }
    );
}

document.addEventListener('DOMContentLoaded', function () {
    // Handlers are bound here, not in the markup: the Content-Security-Policy runs no inline script
    document.getElementById('use-location').addEventListener('click', getLocation);
    document.getElementById('show-address-search').addEventListener('click', showAddressSearch);
    document.getElementById('geocode-address').addEventListener('click', geocodeAddress);
    document.getElementById('lat').addEventListener('change', reverseGeocode);
    document.getElementById('lon').addEventListener('change', reverseGeocode);
    document.getElementById('feed-form').addEventListener('submit', function (e) {
        if (!validateForm()) {
            e.preventDefault();
        }
    });
    document.querySelectorAll('[data-copy]').forEach(function (button) {
        button.addEventListener('click', function () {
            copyToClipboard(button.dataset.copy, button);
        });
    });

    // The browser's zone until a place is chosen, when the list has it
    const zone = document.getElementById('zone');
    const browserZone = Intl.DateTimeFormat().resolvedOptions().timeZone;
    if (zone && [...zone.options].some(option => option.value === browserZone)) {
        zone.value = browserZone;
    }

    const addressInput = document.getElementById('address-input');
    if (addressInput) {
        addressInput.addEventListener('keypress', function (e) {
            if (e.key === 'Enter') {
                e.preventDefault();
                geocodeAddress();
            }
        });
    }
});
