// Canonical JSON for the exact built-in types used in physical dice jobs.
// Unsupported types return NotImplemented so the caller can use json.dumps.
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <algorithm>
#include <array>
#include <charconv>
#include <cmath>
#include <cstdint>
#include <memory>
#include <new>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <utility>
#include <vector>

namespace {
constexpr std::size_t max_keys = 64;
constexpr std::size_t max_schemas = 512;
using Keys = std::array<PyObject *, max_keys>;

struct Decref {
    void operator()(PyObject *obj) const noexcept { Py_XDECREF(obj); }
};
using Owned = std::unique_ptr<PyObject, Decref>;

struct Field {
    Owned key;
    std::string escaped;
    std::size_t index;
};

struct Cache {
    // Strong references keep addresses valid until the cache is discarded.
    std::unordered_map<std::size_t, std::shared_ptr<const std::vector<Field>>> schemas;
    Owned escape_ascii;
};

struct Module { Cache *cache; };

bool append_unicode(std::string &out, PyObject *text) {
    Py_ssize_t length;
    const char *bytes = PyUnicode_AsUTF8AndSize(text, &length);
    if (!bytes) return false;
    out.append(bytes, static_cast<std::size_t>(length));
    return true;
}

bool append_quoted(Cache &cache, std::string &out, PyObject *text) {
    if (PyUnicode_IS_ASCII(text)) {
        const auto *data = PyUnicode_1BYTE_DATA(text);
        const auto size = PyUnicode_GET_LENGTH(text);
        const auto safe = [](unsigned char c) { return c >= 32 && c < 127 && c != '"' && c != '\\'; };
        if (std::all_of(data, data + size, safe)) {
            out.push_back('"');
            out.append(reinterpret_cast<const char *>(data), static_cast<std::size_t>(size));
            out.push_back('"');
            return true;
        }
    }
    Owned escaped(PyObject_CallOneArg(cache.escape_ascii.get(), text));
    return escaped && append_unicode(out, escaped.get());
}

struct Encoder {
    Cache &cache;
    std::string output;
    std::unordered_map<PyObject *, std::pair<std::size_t, std::size_t>> seen;

    bool dictionary(PyObject *value, unsigned depth) {
        const auto count = static_cast<std::size_t>(PyDict_Size(value));
        if (count > max_keys) return false;
        Keys keys, values;
        Py_ssize_t pos = 0;
        PyObject *key, *child;
        std::size_t n = 0, hash = count;
        while (PyDict_Next(value, &pos, &key, &child)) {
            if (!PyUnicode_CheckExact(key)) return false;
            keys[n] = key; values[n++] = child;
            hash = (hash ^ (reinterpret_cast<std::uintptr_t>(key) >> 3)) * 1099511628211ull;
        }
        auto it = cache.schemas.find(hash);
        // A cache hit is based on the full, ordered sequence of immutable keys.
        if (it == cache.schemas.end() || it->second->size() != count ||
            !std::all_of(it->second->begin(), it->second->end(), [&](const Field &f) { return keys[f.index] == f.key.get(); })) {
            if (cache.schemas.size() >= max_schemas) cache.schemas.clear();
            std::vector<Field> schema;
            schema.reserve(count);
            for (std::size_t j = 0; j < count; ++j) {
                Field f{Owned(Py_NewRef(keys[j])), {}, j};
                if (!append_quoted(cache, f.escaped, keys[j])) return false;
                f.escaped.push_back(':');
                schema.push_back(std::move(f));
            }
            std::sort(schema.begin(), schema.end(), [](const Field &a, const Field &b) {
                return PyUnicode_Compare(a.key.get(), b.key.get()) < 0;
            });
            it = cache.schemas.insert_or_assign(hash, std::make_shared<const std::vector<Field>>(std::move(schema))).first;
        }
        // A recursive descent can evict the schema while this object is emitted.
        const auto schema = it->second;
        output.push_back('{');
        for (std::size_t j = 0; j < count; ++j) {
            if (j) output.push_back(',');
            const auto &field = (*schema)[j];
            output += field.escaped;
            if (!write(values[field.index], depth + 1)) return false;
        }
        output.push_back('}');
        return true;
    }

    bool write(PyObject *value, unsigned depth) {
        if (depth > 64) return false;
        if (value == Py_None) { output += "null"; return true; }
        if (value == Py_True || value == Py_False) { output += value == Py_True ? "true" : "false"; return true; }
        if (PyUnicode_CheckExact(value)) return append_quoted(cache, output, value);
        if (PyLong_CheckExact(value)) {
            int overflow = 0;
            long long number = PyLong_AsLongLongAndOverflow(value, &overflow);
            if (overflow) {
                Owned repr(PyObject_Repr(value));
                return repr && append_unicode(output, repr.get());
            }
            char bytes[32];
            auto end = std::to_chars(bytes, bytes + sizeof bytes, number).ptr;
            output.append(bytes, end);
            return true;
        }
        if (PyFloat_CheckExact(value)) {
            if (!std::isfinite(PyFloat_AS_DOUBLE(value))) return false;
            Owned repr(PyObject_Repr(value));
            return repr && append_unicode(output, repr.get());
        }
        if (!PyDict_CheckExact(value) && !PyList_CheckExact(value) && !PyTuple_CheckExact(value)) return false;
        if (auto found = seen.find(value); found != seen.end()) {
            output.append(output, found->second.first, found->second.second);
            return true;
        }
        const auto start = output.size();
        if (PyDict_CheckExact(value)) {
            if (!dictionary(value, depth)) return false;
        } else {
            output.push_back('[');
            const auto n = PySequence_Fast_GET_SIZE(value);
            for (Py_ssize_t i = 0; i < n; ++i) {
                if (i) output.push_back(',');
                if (!write(PySequence_Fast_GET_ITEM(value, i), depth + 1)) return false;
            }
            output.push_back(']');
        }
        seen.emplace(value, std::make_pair(start, output.size()-start));
        return true;
    }
};

PyObject *dumps(PyObject *module, PyObject *value) {
    try {
        auto *state = static_cast<Module *>(PyModule_GetState(module));
        Encoder enc{*state->cache, {}, {}};
        enc.output.reserve(512);
        if (!enc.write(value, 0)) {
            if (PyErr_Occurred()) return nullptr;
            Py_RETURN_NOTIMPLEMENTED;
        }
        return PyUnicode_DecodeASCII(enc.output.data(), enc.output.size(), "strict");
    } catch (const std::bad_alloc &) {
        return PyErr_NoMemory();
    } catch (const std::length_error &) {
        PyErr_SetString(PyExc_OverflowError, "physical job JSON exceeds the native string limit");
        return nullptr;
    }
}

PyMethodDef methods[] = {{"dumps", dumps, METH_O, "Canonical, compact ASCII JSON for built-in objects."}, {nullptr}};
void free_module(void *module) {
    auto *state = static_cast<Module *>(PyModule_GetState(static_cast<PyObject *>(module)));
    if (state) { delete state->cache; state->cache = nullptr; }
}
PyModuleDef definition = {PyModuleDef_HEAD_INIT, "_dprpack", nullptr, sizeof(Module), methods, nullptr, nullptr, nullptr, free_module};
}

PyMODINIT_FUNC PyInit__dprpack() {
    Owned json(PyImport_ImportModule("_json"));
    if (!json) return nullptr;
    Owned quote(PyObject_GetAttrString(json.get(), "encode_basestring_ascii"));
    if (!quote) return nullptr;
    Owned module(PyModule_Create(&definition));
    if (!module) return nullptr;
    auto *state = static_cast<Module *>(PyModule_GetState(module.get()));
    state->cache = new (std::nothrow) Cache{{}, std::move(quote)};
    if (!state->cache) return PyErr_NoMemory();
    return module.release();
}
