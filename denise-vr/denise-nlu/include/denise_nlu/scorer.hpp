#pragma once

#include <cstddef>
#include <optional>
#include <string>
#include <string_view>
#include <unordered_map>
#include <utility>
#include <vector>

namespace deniseNlu
{

/// One dictionary match selected by the caller. Keep the strings alive through score().
/// For "don't sit down", the intent ID is "sit" and the phrase "sit down" spans [6, 14).
struct Candidate
{
    std::string_view text;       ///< Entire normalized utterance after removing the wake word.
    std::string_view candidate;  ///< Intent ID. The caller verifies the ID-to-phrase mapping.
    std::string_view phrase;     ///< Exact dictionary wording at the selected occurrence.
    std::size_t startByte;       ///< Inclusive UTF-8 byte offset in text.
    std::size_t endByte;         ///< Exclusive UTF-8 byte offset in text.
};

/// Why the scorer returned or withheld a prediction.
enum class Error
{
    none,           ///< A prediction is available, including a possible score of zero.
    invalidModel,   ///< No successful model load since construction or the last failure.
    invalidInput,   ///< The normalized text, intent ID or matched span is invalid.
    noFeatures      ///< The model recognizes no features in this input. It abstains.
};

/// Binary support for the proposed action. The caller owns the decision policy.
struct Result
{
    Error error;
    std::optional<double> score; ///< Uncalibrated support in [0, 1], present only on success.
    std::string version;         ///< Model version on success or abstention, empty on error.
};

/// Optional intermediate values for comparing native inference with Python.
struct Trace
{
    /// Nonzero (model feature index, normalized TF-IDF weight) pairs in index order.
    std::vector<std::pair<std::size_t, double>> weights;
    double linear = 0;           ///< Intercept plus weighted feature contributions, before the sigmoid.
};

/// Owns one model. Load once, then score independent candidates without retaining input.
class Scorer
{
public:
    /// Read and validate a .nlu file. Returns false on I/O or format errors.
    /// A failed load clears the previous model to avoid using stale coefficients.
    bool load(const std::string& modelPath);

    /// Parse a complete model from memory using the same checks as load().
    /// The scorer owns all data it needs after return. Failure leaves it unloaded.
    bool loadBytes(std::string_view modelBytes);

    /// Score exactly one proposed intent using the surrounding words in the utterance.
    /// Supply a trace to inspect the calculation. Each call first clears that trace.
    /// Inspect Result::error before using the score. No threshold is applied here.
    Result score(const Candidate& match, Trace* trace = nullptr) const;

private:
    /// Parameters for one word or word pair learned during training.
    struct Feature
    {
        std::size_t index;
        double inverseDocumentFrequency;
        double coefficient;
    };

    std::string modelVersion;
    std::string featureRepresentation;
    double modelIntercept = 0;
    std::unordered_map<std::string, Feature> featuresByName;
};

}
