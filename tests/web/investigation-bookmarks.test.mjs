import assert from 'node:assert/strict';
import {bookmarkSchemaVersion, bookmarkStorageKey, createBookmarkArchive, validateBookmarkArchive, readBookmarks} from '../../web/investigation.mjs';

const entry = {id: 'book-1', cursorMs: 2000, note: 'marker occluded', createdAt: '2027-01-01T12:00:00.000Z', updatedAt: '2027-01-01T12:01:00.000Z', source: 'synthetic fixture'};
const archive = createBookmarkArchive([entry], new Date('2027-01-01T12:02:00.000Z'));
assert.equal(archive.schemaVersion, bookmarkSchemaVersion);
assert.deepEqual(validateBookmarkArchive(JSON.parse(JSON.stringify(archive))).bookmarks, [entry]);
assert.throws(() => validateBookmarkArchive({...archive, exportedAt: 'yesterday'}), /malformed/);
assert.throws(() => validateBookmarkArchive({...archive, bookmarks: [{...entry, createdAt: '2027-02-30T12:00:00.000Z'}]}), /Invalid bookmark/);
assert.throws(() => validateBookmarkArchive({...archive, bookmarks: [{...entry, cursorMs: -1}]}), /Invalid bookmark/);
assert.throws(() => validateBookmarkArchive({...archive, bookmarks: [{...entry, localPath: '/private/log.ulg'}]}), /Invalid bookmark/);
assert.throws(() => validateBookmarkArchive({...archive, bookmarks: [{...entry, note: 'x'.repeat(2001)}]}), /Invalid bookmark/);

const values = new Map([[bookmarkStorageKey, JSON.stringify(archive)]]);
const storage = {getItem: key => values.get(key) ?? null, setItem: (key, value) => values.set(key, value)};
assert.deepEqual(readBookmarks(storage), [entry]);
values.set(bookmarkStorageKey, '{broken');
assert.match(readBookmarks(storage).error, /JSON|position/i);

const exported = JSON.stringify(createBookmarkArchive([entry]));
for (const forbidden of ['/private/', 'cameraBytes', 'framePayload', 'absolutePath']) assert.equal(exported.includes(forbidden), false);
console.log('bookmark archive round trip, timestamp validation, storage recovery, and privacy boundary passed');
