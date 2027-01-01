# frozen_string_literal: true

# Publishes the notes in Posts/ as blog posts, written the way Obsidian saves them.
# A note needs a `date` property. Title and address come from the file name unless
# the note has `title` or `slug` properties.
module Obsidian
  FOLDER = "Posts"
  # Code is matched first so that nothing inside it is changed.
  CODE = /^(?<fence>`{3,}|~{3,}).*?^\k<fence>[`~]*\s*$|(?<tick>`+)(?!`)[^\n]+?(?<!`)\k<tick>(?!`)/m.freeze

  LABEL = /\[(?:\\.|\[[^\[\]]*\]|[^\[\]])*\]/.freeze # [text], [text with [brackets]]

  module_function

  def read_posts(site)
    Dir.glob("#{FOLDER}/**/*.md", :base => site.source).sort.filter_map do |relative|
      doc = Jekyll::Document.new(site.in_source_dir(relative), :site => site, :collection => site.posts)
      name = File.basename(relative, ".md")
      own = front_matter(doc.path, relative)
      raise Jekyll::Errors::FatalException, "#{relative} needs a date property, such as date: 2027-01-31" unless own["date"]

      doc.read
      doc.data["title"] = (own["title"] || name).to_s
      doc.data["slug"] = Jekyll::Utils.slugify((own["slug"] || name).to_s)
      doc.data["layout"] ||= "post"
      doc.data["draft"] = false # Jekyll calls anything outside _posts a draft, which hides it from the feed
      doc.data["render_with_liquid"] = false # notes may show {{ }} as text
      doc.data["note"] = name
      doc if site.publisher.publish?(doc)
    end
  end

  def front_matter(path, relative)
    SafeYAML.load(File.read(path, :encoding => "bom|utf-8")[/\A---\s*\n(.*?)^---\s*$/m, 1] || "") || {}
  rescue Psych::SyntaxError => e
    raise Jekyll::Errors::FatalException, "#{relative}: the properties at the top are not valid (#{e.message})"
  end

  class Converter
    def initialize(site)
      @site = site
      @posts = site.posts.docs.to_h { |doc| [doc.data["note"].to_s.downcase, doc] }
      @files = Dir.glob("Attachments/**/*", :base => site.source).select { |f| File.file?(site.in_source_dir(f)) }
    end

    def convert(doc)
      @doc = doc
      text = doc.content
      parts = []
      last = 0
      text.scan(CODE) do
        match = Regexp.last_match
        parts << prose(text[last...match.begin(0)]) << match[0]
        last = match.end(0)
      end
      (parts << prose(text[last..])).join
    end

    private

    def prose(text)
      text = text.gsub(/%%.*?%%/m, "")
      text = text.gsub(/!\[\[([^\[\]]+)\]\]/) { embed(Regexp.last_match(1)) }
      text = text.gsub(/\[\[([^\[\]]+)\]\]/) { link(Regexp.last_match(1)) }
      text = text.gsub(/(!#{LABEL}\()(?!\w+:|\/)<?([^)>]+?)>?\)/) { "#{Regexp.last_match(1)}#{file_url(Regexp.last_match(2))})" }
      text = text.gsub(/(?<!!)(#{LABEL}\()(?!\w+:|\/|#)<?([^)>]+?\.md)(#[^)>]*)?>?\)/) { markdown_link(Regexp.last_match) }
      text = text.gsub(/==(?=\S)([^=\n]+?)(?<=\S)==/, '<mark>\1</mark>')
      text.gsub(/^> \[!(\w+)\][+-]?[ \t]*(.*)$/) do
        kind, title = Regexp.last_match.captures
        "> **#{title.empty? ? kind.capitalize : title}**\n>"
      end
    end

    def embed(target)
      name, *options = target.split(/\\?\|/).map(&:strip)
      unless File.extname(name).match?(/\A\.(png|jpe?g|gif|svg|webp|avif|bmp)\z/i)
        warn_about("![[#{target}]] embeds something other than an image, so it became a link")
        return link(target)
      end

      size = options.find { |o| o.match?(/\A\d+(x\d+)?\z/) }
      alt = CGI.escapeHTML((options - [size]).first || "")
      width, height = size.to_s.split("x")
      attributes = [(%(width="#{width}") if width), (%(height="#{height}") if height)].compact.map { |a| " #{a}" }.join
      %(<img src="#{file_url(name)}" alt="#{alt}"#{attributes}>)
    end

    def link(target)
      address, label = target.split(/\\?\|/, 2).map(&:strip)
      note, heading = address.split("#", 2)
      label ||= note.empty? ? heading : File.basename(note)
      return "[#{label}](##{Obsidian.heading_id(heading)})" if note.empty?
      return "[#{label}](#{file_url(note)})" if File.extname(note).match?(/\A\.(?!md\z)[a-z]\w{1,4}\z/i) && find_file(note)

      url = note_url(note)
      return label unless url

      "[#{label}](#{url}#{"##{Obsidian.heading_id(heading)}" if heading})"
    end

    def markdown_link(match)
      url = note_url(CGI.unescape(match[2].gsub("+", "%2B")))
      return match[1][/\[(.*)\]/, 1] unless url

      "#{match[1]}#{url}#{match[3]})"
    end

    def note_url(note)
      found = @posts[File.basename(note, ".md").downcase]
      return @site.baseurl.to_s + found.url if found

      warn_about("links to the note '#{note}', which is not published, so it became plain text")
      nil
    end

    def find_file(name)
      wanted = Addressable::URI.unencode(name).sub(%r!\A(\.\.?/)+!, "").downcase
      @files.find { |f| f.downcase == wanted } || @files.find { |f| f.downcase.end_with?("/#{File.basename(wanted)}") }
    end

    def file_url(name)
      file = find_file(name)
      raise Jekyll::Errors::FatalException, "#{@doc.relative_path} uses #{name}, which is not in Attachments" unless file

      "#{@site.baseurl}/#{Jekyll::URL.escape_path(file)}"
    end

    def warn_about(message)
      Jekyll.logger.warn "Obsidian:", "#{@doc.relative_path} #{message}"
    end
  end

  # The first paragraph as plain text, for the feed and search engines.
  def summary(site, markdown)
    html = site.find_converter_instance(Jekyll::Converters::Markdown).convert(markdown)
    text = CGI.unescapeHTML(html[%r!<p>(.*?)</p>!m, 1].to_s.gsub(/<[^>]+>/, "")).split.join(" ")
    text.length > 200 ? "#{text[0, 200].sub(/\s\S*\z/, "")}…" : text
  end

  def heading_id(text)
    Jekyll::Utils.slugify(text.gsub(/<[^>]+>/, ""))
  end
end

Jekyll::Hooks.register :site, :post_read do |site|
  site.posts.docs.concat(Obsidian.read_posts(site)).sort!
  clash = site.posts.docs.group_by(&:url).find { |_, docs| docs.size > 1 }
  raise Jekyll::Errors::FatalException, "Same address for #{clash.last.map(&:relative_path).join(" and ")}" if clash

  converter = Obsidian::Converter.new(site)
  site.posts.docs.each do |doc|
    doc.content = converter.convert(doc)
    doc.data["excerpt"] ||= Obsidian.summary(site, doc.content)
  end
end

# CommonMark leaves headings without ids, which [[#Heading]] links need.
Jekyll::Hooks.register :documents, :post_convert do |doc|
  doc.content = doc.content.gsub(%r!<h([1-6])>(.*?)</h\1>!m) { %(<h#{$1} id="#{Obsidian.heading_id($2)}">#{$2}</h#{$1}>) }
end
