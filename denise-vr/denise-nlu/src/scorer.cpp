#include "denise_nlu/scorer.hpp"

#include <algorithm>
#include <cmath>
#include <fstream>
#include <locale>
#include <map>
#include <sstream>

namespace deniseNlu
{
namespace
{

constexpr std::size_t maximumModelBytes = 8 * 1024 * 1024;
constexpr std::size_t maximumTextBytes = 4096;
constexpr std::size_t maximumFeatureCount = 65536;

/// Test for lowercase ASCII independently of the machine's current locale.
bool isLowercaseLetter(unsigned char byte)
{
    return byte >= 'a' && byte <= 'z';
}

/// Recognize the ten ASCII digits used in words and identifiers.
bool isDecimalDigit(unsigned char byte)
{
    return byte >= '0' && byte <= '9';
}

/// Mirror the Python tokenizer, which treats all non-ASCII characters as word content.
/// UTF-8 validation runs first, so all bytes of a multibyte character stay together.
bool isWordByte(unsigned char byte)
{
    return isLowercaseLetter(byte) || isDecimalDigit(byte) || byte >= 128;
}

/// Reject malformed UTF-8 and ASCII control characters in a text or feature field.
bool isValidText(std::string_view text)
{
    std::size_t byteOffset = 0;
    while (byteOffset < text.size())
    {
        const unsigned char leadingByte = text[byteOffset++];
        if (leadingByte < 32 || leadingByte == 127)
        {
            return false;
        }
        if (leadingByte < 128)
        {
            continue;
        }

        // A multibyte sequence starts with C2..DF, E0..EF or F0..F4.
        // Check the remaining length before inspecting the second byte.
        if (leadingByte < 0xc2 || leadingByte > 0xf4)
        {
            return false;
        }
        const std::size_t continuationCount =
            leadingByte < 0xe0 ? 1 : (leadingByte < 0xf0 ? 2 : 3);
        if (continuationCount > text.size() - byteOffset)
        {
            return false;
        }

        // E0 and F0 can encode shorter characters using too many bytes.
        // ED can reach UTF-16 surrogates, and F4 can exceed Unicode's U+10FFFF.
        const unsigned char secondByte = text[byteOffset];
        if ((leadingByte == 0xe0 && secondByte < 0xa0) ||
            (leadingByte == 0xf0 && secondByte < 0x90) ||
            (leadingByte == 0xed && secondByte >= 0xa0) ||
            (leadingByte == 0xf4 && secondByte >= 0x90))
        {
            return false;
        }

        // Every continuation byte must start with the two bits 10.
        const auto sequenceEnd = byteOffset + continuationCount;
        while (byteOffset < sequenceEnd)
        {
            if ((text[byteOffset++] & 0xc0) != 0x80)
            {
                return false;
            }
        }
    }
    return true;
}

/// Check a short ASCII identifier. Only model versions may use hyphens or start
/// with a character other than a lowercase letter.
bool isValidIdentifier(std::string_view identifier, bool isModelVersion)
{
    if (identifier.empty() || identifier.size() > 64 ||
        (!isModelVersion && !isLowercaseLetter(identifier.front())))
    {
        return false;
    }
    for (const unsigned char byte : identifier)
    {
        if (!isLowercaseLetter(byte) && !isDecimalDigit(byte) &&
            byte != '_' && !(isModelVersion && byte == '-'))
        {
            return false;
        }
    }
    return true;
}

/// Read one finite decimal parameter, rejecting trailing text and out-of-range values.
bool parseParameter(std::string_view field, double minimum, double maximum, double& value)
{
    if (field.empty() || field.size() > 64 ||
        field.find_first_not_of("0123456789eE+-.") != std::string_view::npos)
    {
        return false;
    }

    // Python uses a dot for decimal fractions, even on a host using decimal commas.
    std::istringstream numberStream(std::string(field), std::ios::in);
    numberStream.imbue(std::locale::classic());
    return (numberStream >> value) && numberStream.eof() &&
           std::isfinite(value) && minimum <= value && value <= maximum;
}

/// Consume one LF-terminated row. The output array determines the exact column count.
/// Each field is a view into the original buffer, valid while loadBytes() runs.
template<std::size_t columnCount>
bool readModelRow(std::string_view& remainingBytes, std::string_view (&columns)[columnCount])
{
    const auto newlineOffset = remainingBytes.find('\n');
    if (newlineOffset == std::string_view::npos)
    {
        return false;
    }
    auto row = remainingBytes.substr(0, newlineOffset);
    remainingBytes.remove_prefix(newlineOffset + 1);

    for (std::size_t column = 0; column + 1 < columnCount; ++column)
    {
        const auto tabOffset = row.find('\t');
        if (tabOffset == std::string_view::npos)
        {
            return false;
        }
        columns[column] = row.substr(0, tabOffset);
        row.remove_prefix(tabOffset + 1);
    }
    columns[columnCount - 1] = row;
    return row.find('\t') == std::string_view::npos;
}

/// A word or question mark with its original half-open byte range.
struct Token
{
    std::string_view text;
    std::size_t startByte;
    std::size_t endByte;
};

/// Split normalized text into tokens without copying their contents.
/// Keep internal apostrophes in contractions and preserve each question mark.
std::vector<Token> tokenize(std::string_view text)
{
    std::vector<Token> tokens;
    std::size_t byteOffset = 0;
    while (byteOffset < text.size())
    {
        const auto tokenStart = byteOffset;
        if (isWordByte(text[byteOffset]))
        {
            ++byteOffset;
            while (byteOffset < text.size())
            {
                if (isWordByte(text[byteOffset]))
                {
                    ++byteOffset;
                }
                else if (text[byteOffset] == '\'' && byteOffset + 1 < text.size() &&
                         isWordByte(text[byteOffset + 1]))
                {
                    byteOffset += 2; // Consume the apostrophe and the next word byte.
                }
                else
                {
                    break;
                }
            }
        }
        else
        {
            ++byteOffset;
            if (text[tokenStart] != '?')
            {
                continue;
            }
        }
        const auto tokenText = text.substr(tokenStart, byteOffset - tokenStart);
        tokens.push_back(
        {
            tokenText, tokenStart, byteOffset
        });
    }
    return tokens;
}

/// Verify the exact occurrence supplied by the caller. A matching substring alone
/// would allow "sit" inside "unsit" or a range that splits a UTF-8 character.
bool isCompletePhrase(const Candidate& match, const std::vector<Token>& tokens)
{
    if (match.startByte >= match.endByte || match.endByte > match.text.size())
    {
        return false;
    }
    const auto phraseLength = match.endByte - match.startByte;
    if (match.text.substr(match.startByte, phraseLength) != match.phrase)
    {
        return false;
    }

    // Every word must align with a token, with exactly one space between words.
    auto expectedStart = match.startByte;
    for (const auto& token : tokens)
    {
        if (token.endByte <= match.startByte)
        {
            continue;
        }
        if (token.startByte != expectedStart || token.endByte > match.endByte ||
            token.text == "?")
        {
            return false;
        }
        if (token.endByte == match.endByte)
        {
            return true;
        }
        if (match.text[token.endByte] != ' ')
        {
            return false;
        }
        expectedStart = token.endByte + 1;
    }
    return false;
}

/// Convert the linear prediction to a score in [0, 1]. Both branches compute
/// the logistic sigmoid using a nonpositive exponent to avoid overflow.
double sigmoid(double linearPrediction)
{
    const double exponential = std::exp(-std::abs(linearPrediction));
    if (linearPrediction >= 0)
    {
        return 1 / (1 + exponential);
    }
    return exponential / (1 + exponential);
}

}

/// Check the file size before allocating the buffer and delegate parsing to loadBytes().
bool Scorer::load(const std::string& modelPath)
{
    *this = Scorer();
    std::ifstream modelFile(modelPath, std::ios::binary | std::ios::ate);
    const auto fileSize = modelFile.tellg();
    if (fileSize <= 0 || fileSize > static_cast<std::streamoff>(maximumModelBytes))
    {
        return false;
    }
    std::string modelBytes(static_cast<std::size_t>(fileSize), '\0');
    return modelFile.seekg(0) && modelFile.read(modelBytes.data(), fileSize) &&
           loadBytes(modelBytes);
}

/// Validate the header and each feature before making the model available for scoring.
bool Scorer::loadBytes(std::string_view modelBytes)
{
    *this = Scorer();
    std::string_view header[7];
    if (modelBytes.size() > maximumModelBytes || !readModelRow(modelBytes, header))
    {
        return false;
    }

    const auto& [schema, tokenizer, version, representation, positiveLabel,
                 declaredCount, interceptField] = header;
    const bool knownRepresentation = representation == "full" ||
        representation == "masked" || representation == "combined";
    if (schema != "DNLU1" || tokenizer != "words1" || !isValidIdentifier(version, true) ||
        !knownRepresentation || positiveLabel != "1" ||
        !parseParameter(interceptField, -1e6, 1e6, modelIntercept))
    {
        return false;
    }

    // Derive the size from actual rows before trusting the count in the header.
    const std::size_t featureCount = std::count(modelBytes.begin(), modelBytes.end(), '\n');
    if (featureCount == 0 || featureCount > maximumFeatureCount ||
        declaredCount != std::to_string(featureCount))
    {
        return false;
    }

    decltype(featuresByName) validatedFeatures;
    for (std::size_t featureIndex = 0; featureIndex < featureCount; ++featureIndex)
    {
        std::string_view columns[4];
        if (!readModelRow(modelBytes, columns))
        {
            return false;
        }
        const auto& [indexField, featureName, frequencyField, coefficientField] = columns;
        const auto prefix = featureName.substr(0, 2);
        const bool allowedChannel = (prefix == "m:" && representation != "full") ||
                                     (prefix == "f:" && representation != "masked");
        if (indexField != std::to_string(featureIndex) || !allowedChannel ||
            featureName.size() <= 2 || featureName.size() > maximumTextBytes + 2 ||
            !isValidText(featureName))
        {
            return false;
        }

        Feature feature;
        feature.index = featureIndex;
        if (!parseParameter(frequencyField, 1, 100, feature.inverseDocumentFrequency) ||
            !parseParameter(coefficientField, -1e6, 1e6, feature.coefficient))
        {
            return false;
        }
        if (!validatedFeatures.emplace(featureName, feature).second)
        {
            return false; // A duplicate name would make the feature index ambiguous.
        }
    }
    if (!modelBytes.empty())
    {
        return false; // Unconsumed bytes indicate an unterminated final row.
    }
    featuresByName = std::move(validatedFeatures);
    modelVersion = version;
    featureRepresentation = representation;
    return true;
}

/// Build a sparse TF-IDF vector and evaluate the fitted logistic regression.
/// The intent ID is checked for format but never becomes a learned feature.
Result Scorer::score(const Candidate& match, Trace* trace) const
{
    if (trace)
    {
        *trace = Trace();
    }
    if (featuresByName.empty())
    {
        return
        {
            Error::invalidModel, std::nullopt, ""
        };
    }
    if (match.text.size() > maximumTextBytes || !isValidIdentifier(match.candidate, false) ||
        !isValidText(match.text) ||
        match.text.find_first_of("ABCDEFGHIJKLMNOPQRSTUVWXYZ") != std::string_view::npos)
    {
        return
        {
            Error::invalidInput, std::nullopt, ""
        };
    }
    const auto tokens = tokenize(match.text);
    if (!isCompletePhrase(match, tokens))
    {
        return
        {
            Error::invalidInput, std::nullopt, ""
        };
    }

    // Store only features seen in this utterance. Iterating by model index keeps
    // floating-point sums reproducible regardless of hash table iteration order.
    struct FeatureCount
    {
        const Feature* feature;
        std::size_t occurrences = 0;
    };
    std::map<std::size_t, FeatureCount> countsByIndex;

    // The vocabulary is fixed at training time. Unknown features contribute nothing.
    const auto countFeature = [&](const std::string& featureName)
    {
        const auto foundFeature = featuresByName.find(featureName);
        if (foundFeature == featuresByName.end())
        {
            return;
        }

        // The pointer stays valid because scoring never modifies the model.
        const auto& feature = foundFeature->second;
        auto& count = countsByIndex[feature.index];
        count.feature = &feature;
        ++count.occurrences;
    };

    // Count single words and adjacent pairs. Start a fresh pair history for
    // each channel so no pair crosses from full text into masked text.
    const auto countChannel = [&](bool maskPhrase)
    {
        const std::string prefix = maskPhrase ? "m:" : "f:";
        std::string_view previousWord;
        for (const auto& token : tokens)
        {
            auto currentWord = token.text;
            if (maskPhrase && token.startByte >= match.startByte &&
                token.startByte < match.endByte)
            {
                // "don't sit down" becomes "don't @". Emit the marker once
                // for "sit" and skip "down", preserving "don't" as context.
                if (token.startByte != match.startByte)
                {
                    continue;
                }
                currentWord = "@";
            }

            countFeature(prefix + std::string(currentWord));
            if (!previousWord.empty())
            {
                countFeature(prefix + std::string(previousWord) + " " + std::string(currentWord));
            }
            previousWord = currentWord;
        }
    };

    if (featureRepresentation != "masked")
    {
        countChannel(false);
    }
    if (featureRepresentation != "full")
    {
        countChannel(true);
    }
    if (countsByIndex.empty())
    {
        // An intercept alone would produce a score without any evidence.
        return
        {
            Error::noFeatures, std::nullopt, modelVersion
        };
    }

    // Multiply each count by its learned inverse document frequency (IDF).
    // Use one Euclidean length for both channels, as in the Python vectorizer.
    double squaredLength = 0;
    for (const auto& entry : countsByIndex)
    {
        const auto& count = entry.second;
        const double weight = count.occurrences * count.feature->inverseDocumentFrequency;
        squaredLength += weight * weight;
    }

    // A known feature has a positive count and IDF >= 1, so the length is
    // nonzero. A coefficient's sign determines whether it raises or lowers
    // the prediction relative to the model's intercept.
    const double vectorLength = std::sqrt(squaredLength);
    double linearPrediction = modelIntercept;
    for (const auto& [featureIndex, count] : countsByIndex)
    {
        const double weight = count.occurrences * count.feature->inverseDocumentFrequency;
        const double normalizedWeight = weight / vectorLength;
        linearPrediction += normalizedWeight * count.feature->coefficient;
        if (trace)
        {
            trace->weights.emplace_back(featureIndex, normalizedWeight);
        }
    }
    if (trace)
    {
        trace->linear = linearPrediction;
    }
    return
    {
        Error::none, sigmoid(linearPrediction), modelVersion
    };
}

}
