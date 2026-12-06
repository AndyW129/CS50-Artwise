// Initialize constants
const detailFields = ['type', 'date', 'artist', 'culture', 'material', 'text'];
const cardFields = new Set(['work_name', ...detailFields, 'location', 'latitude', 'longitude', 'image', 'image_url']);
const encoder = new TextEncoder();
const decimal = '[+-]?(?:[0-9]+(?:\\.[0-9]*)?|\\.[0-9]+)(?:[eE][+-]?[0-9]+)?';
const coordinatePair = new RegExp(`^(${decimal})(?:\\s*,\\s*|\\s+)(${decimal})$`);

// Validate that a value is an object and that it only contains the expected fields
function checkObject(value, fields, label) {
    if (!value || typeof value !== 'object' || Array.isArray(value)) {
        throw new Error(`${label} must be a JSON object.`);
    }
    const unknown = Object.keys(value).find(field => !fields.has(field));
    if (unknown !== undefined) {
        throw new Error(`${label} has an unknown field: ${JSON.stringify(unknown.slice(0, 48))}.`);
    }
}

// Validate id for a local image link
function validId(id) {
    return /^[1-9][0-9]{0,18}$/.test(id) && BigInt(id) <= 9223372036854775807n;
}

// Validate that a value is text and that it does not exceed the field limit
function getText(value, label, fieldLimit, multiline = false) {
    if (value == null) return '';
    if (typeof value !== 'string') throw new Error(`${label} must be text.`);
    const text = value.trim();
    // Check for malformed/null characters and line breaks if multiline is not allowed
    if (/[\u0000\uD800-\uDFFF]/u.test(text) || (!multiline && /[\r\n]/.test(text))) {
        throw new Error(`${label} contains unsupported characters.`);
    }
    if (encoder.encode(text).length > fieldLimit) throw new Error(`${label} is too long.`);
    return text;
}

// Validate that a location is a valid latitude and longitude pair and return a formatted string
function getLocation(card, label) {
    const { latitude, longitude } = card;
    if (latitude == null && longitude == null) return '';

    // Validate longitude, latitude values
    if (!Number.isFinite(latitude) || !Number.isFinite(longitude) ||
        Math.abs(latitude) > 90 || Math.abs(longitude) > 180) {
        throw new Error(`${label} needs a latitude from −90 to 90 and a longitude from −180 to 180.`);
    }

    return `${latitude}, ${longitude}`;
}

// Validate a card and return its fields, image link, and local image information if applicable
function checkCard(card, index, config) {
    const label = `Card ${index + 1}`;
    const fieldLimit = config.maxFieldBytes ?? config.maxBytes;

    // Validate that card does not have any unknown fieldsh
    checkObject(card, cardFields, label);

    // Validate the work name and detail fields, and get the location
    const workName = getText(card.work_name, `${label} name`, fieldLimit);
    if (!workName) throw new Error(`${label} needs a work_name.`);
    const fields = Object.fromEntries(detailFields.map(field => [
        field, getText(card[field], `${label} ${field}`, fieldLimit, field === 'text'),
    ]));
    fields.location = getLocation(card, label, fieldLimit);

    const imageUrl = getText(card.image_url, `${label} image_url`, fieldLimit);
    const image = getText(card.image, `${label} image`, fieldLimit);
    if (imageUrl && image && imageUrl !== image) throw new Error(`${label} has two different image links.`);
    const link = imageUrl || image;
    if (!link && !Object.values(fields).some(Boolean)) {
        throw new Error(`${label} needs at least one detail in addition to its name.`);
    }
    fields.work_name = workName;

    // Validate local image link
    if (link.startsWith('local:')) {
        const local = /^local:\/\/([0-9]+)\/([0-9]+)$/.exec(link);
        if (!local || !validId(local[1]) || !validId(local[2])) {
            throw new Error(`${label} local image must use local://set_id/card_id with valid numeric IDs.`);
        }
        return { fields, link, local, label };
    }
    if (link) {
        let url;
        try { url = new URL(link); } catch { /* Report the same error for malformed and unsupported links. */ }
        if (!url?.hostname || !/^https?:\/\//i.test(link) || url.username || url.password) {
            throw new Error(`${label} image must be an HTTP, HTTPS, or local:// link.`);
        }
        fields.image_source = 'link';
        fields.image_url = url.href;
    }
    return { fields };
}

// Read a JSON array of cards, validate each card, and fetch any local images
export async function readCardsJson(source, config, signal) {
    // Fast check
    if (source.length > config.maxBytes) throw new Error('The pasted JSON exceeds the set upload limit.');

    // More rigorous check using the actual byte length of the string
    let remainingBytes = config.maxBytes - encoder.encode(source).length;
    if (remainingBytes < 0) throw new Error('The pasted JSON exceeds the set upload limit.');

    let data;
    try {
        data = JSON.parse(source.trim());
    } catch {
        throw new Error('The pasted text is not valid JSON. Check quotes, commas, and brackets.');
    }
    if (!Array.isArray(data) || !data.length) throw new Error('Paste a JSON array with at least one card.');
    if (config.maxCards !== null && data.length > config.maxCards) {
        throw new Error(`A set cannot contain more than ${config.maxCards} cards.`);
    }

    // Check every card
    const entries = data.map((card, index) => checkCard(card, index, config));

    // Fetch any local images
    const localFiles = new Map();
    for (const { fields, link, local, label } of entries) {
        if (!local) continue;
        const [, setId, cardId] = local;
        let file = localFiles.get(link);
        if (!file) {
            const path = config.imagePath.replace(/\/0\/cards\/0\/image$/, `/${setId}/cards/${cardId}/image`);
            let response;
            try {
                response = await fetch(path, { signal, credentials: 'same-origin', redirect: 'error' });
            } catch {
                throw new Error(`${label} could not load ${link}. Check that the source set is accessible.`);
            }
            if (!response.ok || !response.headers.get('Content-Type')?.startsWith('image/')) {
                throw new Error(`${label} image ${link} is missing or inaccessible.`);
            }
            if (Number(response.headers.get('Content-Length')) > remainingBytes) {
                throw new Error('The imported set exceeds the upload limit.');
            }
            const image = await response.blob();
            if (!image.size) throw new Error(`${label} image ${link} is empty.`);

            // Create a File object for the local image to be uploaded
            file = new File([image], `artwork-${cardId}`, { type: image.type });
            localFiles.set(link, file);
        }
        remainingBytes -= file.size;
        if (remainingBytes < 0) throw new Error('The imported set exceeds the upload limit.');
        fields.image_source = 'file';
        fields.image_file = file;
    }
    return entries.map(entry => entry.fields);
}
